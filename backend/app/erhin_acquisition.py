"""Reproducible, robots-respecting acquisition of ERHIN/MITECO historical evidence.

Fetches catalogue pages and linked documents, stores raw bytes content-addressed
(immutable, outside the public repo) and emits a manifest with SHA-256, size,
URL, retrieval time, content type and an evidence class. Discovery is never
reported as completeness: every entry carries an explicit status.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Callable
from urllib.parse import urljoin, urlparse, urldefrag, unquote
from urllib.robotparser import RobotFileParser

import httpx

PARSER_VERSION = "erhin-acquisition/1.0"
SCHEMA_VERSION = "1.0"
USER_AGENT = "NIEVE-ERHIN-acquisition/1.0 (+https://github.com/DrRomanSalvador/NIEVE)"
ALLOWED_HOSTS = {"www.miteco.gob.es", "gis.miteco.gob.es", "origin.miteco.gob.es"}
DOC_EXT = (".pdf", ".zip", ".csv", ".xls", ".xlsx", ".gml", ".shp", ".tif", ".tiff")
MAX_BYTES = 60 * 1024 * 1024
MAX_PAGES = 80
MAX_DOCS = 200
BASE = "https://www.miteco.gob.es/es/agua/temas/evaluacion-de-los-recursos-hidricos/erhin/"
SEED_PAGES = [
    BASE + "info-programa-erhin.html",
    BASE + "datos-interes.html",
    BASE + "medicion-seguimiento-manto-nival.html",
    BASE + "modelizacion-volumen-agua-forma-nieve.html",
    BASE + "teledeteccion.html",
    BASE + "glaciares-evolucion-maladeta.html",
    "https://www.miteco.gob.es/es/cartografia-y-sig/ide/descargas/agua/programa-erhin.html",
    "https://www.miteco.gob.es/es/agua/publicaciones/erhin_publicaciones_documentacion.html",
]
YEAR_PAGE = re.compile(r"/erhin/datos-interes/[^/]+\.html$", re.I)
EVIDENCE_CLASS_RULES = [  # (regex on lowercased url, class)
    (r"telenivometros|telenivom", "CARTOGRAPHIC_INVENTORY"),
    (r"pertigas", "CARTOGRAPHIC_INVENTORY"),
    (r"subcuencas|glaciares", "CARTOGRAPHIC_INVENTORY"),
    (r"vafn|aster", "MODEL_OUTPUT"),
    (r"informes|evolucion-recursos|informesnivales", "DERIVED_REPORT"),
    (r"libro|presentacion|triptico|areas-de-estudio|cuencas-control", "DOCUMENTATION"),
]


class _Links(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hrefs: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "a":
            h = dict(attrs).get("href")
            if h:
                self.hrefs.append(h)


def extract_links(html: str, base_url: str) -> list[str]:
    p = _Links()
    p.feed(html)
    out = []
    for h in p.hrefs:
        u = urldefrag(urljoin(base_url, h.strip()))[0]
        if urlparse(u).scheme in ("http", "https") and u not in out:
            out.append(u)
    return out


def is_document(url: str) -> bool:
    u = urlparse(url)
    path = unquote(u.path).lower()
    q = unquote(u.query).lower()
    return path.endswith(DOC_EXT) or any(q.endswith(e) for e in DOC_EXT)


def is_catalogue_page(url: str) -> bool:
    u = urlparse(url)
    return (
        u.hostname == "www.miteco.gob.es"
        and u.path.startswith("/es/")
        and u.path.endswith(".html")
        and "/erhin" in u.path
        and not u.query
    ) or url in SEED_PAGES


def classify(url: str) -> str:
    low = unquote(url).lower()
    for pat, cls in EVIDENCE_CLASS_RULES:
        if re.search(pat, low):
            return cls
    return "UNCLASSIFIED"


def sha256_hex(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


class RobotsGate:
    """Fail-closed: if robots.txt cannot be fetched/parsed, the host is blocked."""

    def __init__(self, client: httpx.Client):
        self.client = client
        self.cache: dict[str, tuple[RobotFileParser | None, str | None, float]] = {}

    def check(self, url: str) -> tuple[bool, str, float]:
        host = urlparse(url).netloc
        if host not in self.cache:
            try:
                r = self.client.get(f"https://{host}/robots.txt")
                if r.status_code != 200:
                    self.cache[host] = (None, f"ROBOTS_HTTP_{r.status_code}", 10.0)
                else:
                    rp = RobotFileParser()
                    rp.parse(r.text.splitlines())
                    delay = rp.crawl_delay(USER_AGENT) or 10.0
                    self.cache[host] = (rp, None, float(delay))
            except Exception as exc:  # noqa: BLE001
                self.cache[host] = (None, f"ROBOTS_UNVERIFIED:{type(exc).__name__}", 10.0)
        rp, err, delay = self.cache[host]
        if rp is None:
            return False, err or "ROBOTS_UNVERIFIED", delay
        if not rp.can_fetch(USER_AGENT, url):
            return False, "ROBOTS_DISALLOWED", delay
        return True, "ROBOTS_ALLOWED", delay


def acquire(
    raw_dir: Path,
    client: httpx.Client | None = None,
    sleep: Callable[[float], None] = time.sleep,
    now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    max_pages: int = MAX_PAGES,
    max_docs: int = MAX_DOCS,
    max_bytes: int = MAX_BYTES,
) -> dict:
    own = client is None
    client = client or httpx.Client(
        headers={"User-Agent": USER_AGENT}, timeout=httpx.Timeout(60.0, connect=10.0), follow_redirects=True
    )
    gate = RobotsGate(client)
    raw_dir.mkdir(parents=True, exist_ok=True)
    entries: list[dict] = []
    seen: set[str] = set()
    pages = list(SEED_PAGES)
    docs: list[tuple[str, str]] = []  # (url, referrer)
    last_req = [0.0]

    def fetch(url: str, kind: str, referrer: str | None) -> dict:
        entry = {"url": url, "kind": kind, "referrer": referrer, "evidence_class": classify(url) if kind == "document" else "CATALOGUE_PAGE"}
        ok, why, delay = gate.check(url)
        entry["robots"] = why
        if not ok:
            entry.update(status="BLOCKED", block_reason=why)
            return entry
        wait = delay - (time.monotonic() - last_req[0])
        if wait > 0 and last_req[0]:
            sleep(wait)
        try:
            body = bytearray()
            with client.stream("GET", url) as r:
                last_req[0] = time.monotonic()
                entry["http_status"] = r.status_code
                entry["content_type"] = r.headers.get("content-type")
                if r.status_code != 200:
                    entry.update(status="BLOCKED", block_reason=f"HTTP_{r.status_code}")
                    return entry
                for chunk in r.iter_bytes():
                    body.extend(chunk)
                    if len(body) > max_bytes:
                        entry.update(status="TRUNCATED_REFUSED", block_reason=f"EXCEEDS_{max_bytes}_BYTES")
                        return entry
        except Exception as exc:  # noqa: BLE001
            last_req[0] = time.monotonic()
            entry.update(status="BLOCKED", block_reason=f"FETCH_ERROR:{type(exc).__name__}")
            return entry
        data = bytes(body)
        digest = sha256_hex(data)
        path = raw_dir / digest[:2] / digest
        if not path.exists():  # immutable, content addressed
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        entry.update(
            status="ACQUIRED",
            size_bytes=len(data),
            sha256=digest,
            retrieved_at=now().strftime("%Y-%m-%dT%H:%M:%SZ"),
            raw_path=f"{digest[:2]}/{digest}",
            _data=data,
        )
        return entry

    try:
        while pages and len(seen) < max_pages:
            url = pages.pop(0)
            if url in seen:
                continue
            seen.add(url)
            e = fetch(url, "catalogue_page", None)
            data = e.pop("_data", None)
            entries.append(e)
            if data is None:
                continue
            for link in extract_links(data.decode("utf-8", "replace"), url):
                host = urlparse(link).hostname
                if host not in ALLOWED_HOSTS:
                    continue
                if is_document(link):
                    if link not in [d[0] for d in docs]:
                        docs.append((link, url))
                elif is_catalogue_page(link) and link not in seen and link not in pages:
                    pages.append(link)
        for link, ref in docs[:max_docs]:
            e = fetch(link, "document", ref)
            e.pop("_data", None)
            entries.append(e)
        for link, ref in docs[max_docs:]:
            entries.append({"url": link, "kind": "document", "referrer": ref, "status": "NOT_ATTEMPTED", "block_reason": "MAX_DOCS_CAP"})
    finally:
        if own:
            client.close()
    return build_manifest(entries, now())


def build_manifest(entries: list[dict], generated_at: datetime) -> dict:
    acquired = [e for e in entries if e["status"] == "ACQUIRED"]
    seen_hash: dict[str, str] = {}
    for e in acquired:  # idempotent dedup: identical bytes under several URLs are recorded once
        if e["sha256"] in seen_hash:
            e["duplicate_of"] = seen_hash[e["sha256"]]
        else:
            seen_hash[e["sha256"]] = e["url"]
    entries = sorted(entries, key=lambda e: (e["kind"], e["url"]))
    docs = [e for e in entries if e["kind"] == "document"]
    summary = {
        "catalogue_pages_acquired": sum(1 for e in acquired if e["kind"] == "catalogue_page"),
        "documents_acquired": sum(1 for e in acquired if e["kind"] == "document"),
        "documents_blocked_or_not_acquired": sum(1 for e in docs if e["status"] != "ACQUIRED"),
        "unique_sha256": len(seen_hash),
        "bytes_acquired": sum(e["size_bytes"] for e in acquired),
        "by_evidence_class": {},
        "completeness_claim": "NONE: acquisition of linked documents only; content parsing is tracked separately",
    }
    for e in docs:
        if e["status"] == "ACQUIRED":
            summary["by_evidence_class"][e["evidence_class"]] = summary["by_evidence_class"].get(e["evidence_class"], 0) + 1
    return {
        "schema_version": SCHEMA_VERSION,
        "parser": PARSER_VERSION,
        "generated_at": generated_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "licence": "MITECO public-sector information; reuse with attribution to Ministerio para la Transición Ecológica y el Reto Demográfico (see https://www.miteco.gob.es/es/aviso-legal.html). Raw files are not redistributed in this repository.",
        "attribution": "Fuente: MITECO, Programa ERHIN",
        "summary": summary,
        "entries": [{k: v for k, v in e.items() if not k.startswith("_")} for e in entries],
    }


def profile_document(data: bytes, url: str) -> dict:
    """Content profile of an acquired document (no values are invented).

    parse_status: TEXT_EXTRACTED (PDF with a text layer), GRAPHIC_ONLY (PDF with no
    text layer: numeric extraction needs OCR/digitisation, not performed),
    ARCHIVE_LISTED (ZIP members enumerated, members not parsed here), UNPARSED.
    """
    import io
    import zipfile

    if data[:5] == b"%PDF-":
        try:
            from pypdf import PdfReader

            r = PdfReader(io.BytesIO(data))
            n = len(r.pages)
            chars = sum(len((r.pages[i].extract_text() or "").strip()) for i in range(min(n, 5)))
            return {"format": "pdf", "pages": n, "text_chars_first5_pages": chars,
                    "parse_status": "TEXT_EXTRACTED" if chars > 200 else "GRAPHIC_ONLY"}
        except Exception as exc:  # noqa: BLE001
            return {"format": "pdf", "parse_status": "UNPARSED", "error": type(exc).__name__}
    if data[:2] == b"PK":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                names = z.namelist()
            return {"format": "zip", "members": len(names), "member_extensions": sorted({n.rsplit(".", 1)[-1].lower() for n in names if "." in n}),
                    "parse_status": "ARCHIVE_LISTED"}
        except Exception as exc:  # noqa: BLE001
            return {"format": "zip", "parse_status": "UNPARSED", "error": type(exc).__name__}
    return {"format": "unknown", "parse_status": "UNPARSED"}


def add_profiles(manifest: dict, raw_dir: Path) -> dict:
    counts: dict[str, int] = {}
    for e in manifest["entries"]:
        if e["status"] == "ACQUIRED" and e["kind"] == "document":
            e["content_profile"] = profile_document((raw_dir / e["raw_path"]).read_bytes(), e["url"])
            k = e["content_profile"]["parse_status"]
            counts[k] = counts.get(k, 0) + 1
    manifest["summary"]["parse_status_counts"] = counts
    return manifest


if __name__ == "__main__":
    import sys

    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/erhin_acquisition_manifest.json")
    raw = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("artifacts/erhin_raw")
    if len(sys.argv) > 3 and sys.argv[3] == "--profile-only":
        m = add_profiles(json.loads(out.read_text()), raw)
    else:
        m = add_profiles(acquire(raw), raw)
    out.write_text(json.dumps(m, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(m["summary"], indent=2))
