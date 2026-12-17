"""Reproducible, robots-respecting acquisition of public MITECO/ERHIN historical documents.

Raw bytes are hashed and kept outside git (data/raw/, ignored); only the manifest is versioned.
Every record carries an explicit ``evidence_category`` so that modelled output (ASTER/VAFN),
cartographic inventory, derived reports and point observations are never mixed.
Nothing here infers coordinates or fills gaps. A fetch that cannot be authorised
(robots.txt unreachable/unparsable, disallowed, oversize) is recorded as a blocker.
"""
from __future__ import annotations

import hashlib
import re
import time
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import unquote, urljoin, urlparse
from urllib.robotparser import RobotFileParser

SCHEMA_VERSION = "erhin-historical-acquisition/1"
PARSER_VERSION = "1.0.0"
USER_AGENT = "NIEVE-ERHIN-acquisition/1.0 (+https://github.com/DrRomanSalvador/NIEVE)"
ALLOWED_HOSTS = ("www.miteco.gob.es", "gis.miteco.gob.es")
DOC_EXT = (".pdf", ".zip", ".csv", ".xls", ".xlsx", ".gml", ".shp", ".tif", ".tiff", ".json")
MAX_DOC_BYTES = 120 * 1024 * 1024
MAX_PAGE_BYTES = 4 * 1024 * 1024
DEFAULT_CRAWL_DELAY = 10.0

LICENCE = {
    "name": "MITECO aviso legal: reutilizacion con cita de fuente (Ley 37/2007, RD 1495/2011)",
    "url": "https://www.miteco.gob.es/es/atencion-al-ciudadano/aviso-legal.html",
    "page_sha256_checked_2026_12_17": "cc5c2eb6271175510677d69a25a62bed5b3c1f34d6a83bc83c4bc85d98f0056e",
    "conditions": ["cite source", "do not alter update-date/conditions metadata", "no implied endorsement by MITECO",
                   "excludes third-party intellectual property"],
    "attribution": "Fuente: Ministerio para la Transicion Ecologica y el Reto Demografico (MITECO), programa ERHIN",
    "third_party_ip_review": "not performed per document; raw files are NOT committed to the repository",
}

SEED_PAGES = (
    "https://www.miteco.gob.es/es/agua/temas/evaluacion-de-los-recursos-hidricos/erhin/info-programa-erhin.html",
    "https://www.miteco.gob.es/es/agua/temas/evaluacion-de-los-recursos-hidricos/erhin/datos-interes.html",
    "https://www.miteco.gob.es/es/cartografia-y-sig/ide/descargas/agua/programa-erhin.html",
    "https://www.miteco.gob.es/es/agua/publicaciones/erhin_publicaciones_documentacion.html",
)

# Ordered: first match wins. Categories follow the mission's separation contract.
CATEGORY_RULES = (
    (r"vafn|aster|filomena|modelo-hidrologico", "MODELLED_ASTER_VAFN"),
    (r"lyr-|gml-|_etrs89|descargafichero|/descargas/|subcuencas|telenivometros|pertigas|areas-de-estudio|cuencas-control", "CARTOGRAPHIC_INVENTORY"),
    (r"galeria|presentacion|triptico", "PROGRAM_DOCUMENTATION"),
    (r"glaciar|maladeta|georradar|balance-masa", "GLACIER_MONITORING"),
    (r"teledeteccion|permanencia", "SATELLITE_REMOTE_SENSING"),
    (r"informes?[-_ %0-9a-z]*nivales|informesn|informes\d|informes_|informes-evolucion|libro|compendio|memoria", "DERIVED_REPORT"),
)
DEFAULT_CATEGORY = "UNCLASSIFIED_DOCUMENT"


class _Links(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hrefs: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "a":
            href = dict(attrs).get("href")
            if href:
                self.hrefs.append(href.strip())


def extract_links(html: str, base_url: str) -> list[str]:
    parser = _Links()
    parser.feed(html)
    out, seen = [], set()
    for href in parser.hrefs:
        if href.startswith(("mailto:", "javascript:", "#", "tel:")):
            continue
        url = urljoin(base_url, href).split("#")[0]
        if url not in seen:
            seen.add(url)
            out.append(url)
    return out


def is_document_url(url: str) -> bool:
    parsed = urlparse(url)
    if parsed.hostname not in ALLOWED_HOSTS:
        return False
    path = unquote(parsed.path).lower()
    return path.endswith(DOC_EXT) or "descargafichero" in path


def is_catalog_page(url: str) -> bool:
    """ERHIN catalogue page in Spanish on the main host (language mirrors are skipped)."""
    parsed = urlparse(url)
    if parsed.hostname != "www.miteco.gob.es" or parsed.query:
        return False
    path = parsed.path
    return path.startswith("/es/") and path.endswith(".html") and "erhin" in path.lower()


def classify(url: str) -> str:
    text = unquote(url).lower()
    for pattern, category in CATEGORY_RULES:
        if re.search(pattern, text):
            return category
    return DEFAULT_CATEGORY


_PERIOD = re.compile(r"(19|20)\d{2}\s*[-_/]\s*((19|20)?\d{2,4})")


def period_hint(url: str) -> str | None:
    """Period literally present in the URL/file name; None when not stated (never guessed)."""
    match = _PERIOD.search(unquote(url))
    return match.group(0) if match else None


def sha256_hex(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class RobotsGate:
    """Fail-closed robots.txt gate: unreachable/unparsable robots => nothing is fetched."""

    def __init__(self, fetch_text):
        self._fetch_text = fetch_text  # callable(url) -> (status:int|None, text:str)
        self._cache: dict[str, tuple[RobotFileParser | None, str]] = {}
        self._query_blocked: dict[str, bool] = {}

    def _load(self, host: str):
        if host not in self._cache:
            try:
                status, text = self._fetch_text(f"https://{host}/robots.txt")
            except Exception as exc:  # noqa: BLE001 - recorded verbatim as blocker
                self._cache[host] = (None, f"ROBOTS_UNVERIFIED: {type(exc).__name__}: {exc}")
            else:
                if status != 200:
                    self._cache[host] = (None, f"ROBOTS_UNVERIFIED: HTTP {status}")
                else:
                    rp = RobotFileParser()
                    rp.parse(text.splitlines())
                    self._query_blocked[host] = any(
                        ln.split("#")[0].strip().lower().replace(" ", "") == "disallow:/*?" for ln in text.splitlines())
                    self._cache[host] = (rp, "OK")
        return self._cache[host]

    def check(self, url: str) -> tuple[bool, str]:
        parsed = urlparse(url)
        rp, reason = self._load(parsed.hostname or "")
        if rp is None:
            return False, reason
        # RobotFileParser lacks wildcard support for "Disallow: /*?"; enforce explicitly.
        if parsed.query and self._query_blocked.get(parsed.hostname or ""):
            return False, "ROBOTS_DISALLOWED: query string (Disallow: /*?)"
        if not rp.can_fetch(USER_AGENT, url):
            return False, "ROBOTS_DISALLOWED"
        return True, "OK"

    def crawl_delay(self, host: str) -> float:
        rp, _ = self._load(host)
        if rp is None:
            return DEFAULT_CRAWL_DELAY
        return float(rp.crawl_delay(USER_AGENT) or DEFAULT_CRAWL_DELAY)


def manifest_entry(*, url: str, status: str, retrieved_at: str, payload: bytes | None = None,
                   content_type: str | None = None, http_status: int | None = None,
                   blocker: str | None = None, discovered_from: str | None = None,
                   local_path: str | None = None, licence: dict | None = None,
                   parse_summary: dict | None = None) -> dict:
    return {
        "source_url": url,
        "discovered_from": discovered_from,
        "evidence_category": classify(url),
        "status": status,  # ACQUIRED | BLOCKED | FAILED
        "blocker": blocker,
        "http_status": http_status,
        "retrieved_at": retrieved_at,
        "content_type": content_type,
        "size_bytes": len(payload) if payload is not None else None,
        "sha256": sha256_hex(payload) if payload is not None else None,
        "local_path": local_path,
        "period_hint_from_url": period_hint(url),
        "licence": licence if licence is not None else LICENCE,
        "parser": {"name": "erhin_historical_acquisition", "version": PARSER_VERSION},
        "schema_version": SCHEMA_VERSION,
        "parse_summary": parse_summary,
    }


def summarise(entries: list[dict]) -> dict:
    by_cat: dict[str, dict] = {}
    for e in entries:
        c = by_cat.setdefault(e["evidence_category"], {"acquired": 0, "blocked": 0, "failed": 0})
        c[{"ACQUIRED": "acquired", "BLOCKED": "blocked"}.get(e["status"], "failed")] += 1
    return {"total": len(entries), "by_category": by_cat}


def sleep_for_delay(delay: float, last: float) -> float:
    wait = delay - (time.monotonic() - last)
    if wait > 0:
        time.sleep(wait)
    return time.monotonic()


def mtime_utc(path) -> str:
    return datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


_YEAR = re.compile(r"\b(19[89]\d|20[0-3]\d)\b")


def summarise_document(payload: bytes, name: str) -> dict:
    """Structural facts read from the bytes themselves (no interpretation of values).

    ZIP: member names/sizes/hashes (nested archives are not expanded).
    PDF: page count, extractable text size and the min/max year tokens present in text.
    Other: size only. Failures are reported, not hidden.
    """
    import zipfile
    from io import BytesIO

    lower = name.lower()
    try:
        if payload[:2] == b"PK" or lower.endswith(".zip"):
            with zipfile.ZipFile(BytesIO(payload)) as zf:
                infos = [i for i in zf.infolist() if not i.is_dir()]
                if len(infos) > 200 or sum(i.file_size for i in infos) > 400 * 1024 * 1024:
                    return {"kind": "zip", "error": "ZIP_LIMIT_EXCEEDED", "members": len(infos)}
                members = [{"name": i.filename, "size": i.file_size, "sha256": sha256_hex(zf.read(i))} for i in infos]
            return {"kind": "zip", "member_count": len(members), "members": members}
        if payload[:5] == b"%PDF-":
            from pypdf import PdfReader

            reader = PdfReader(BytesIO(payload))
            text = "\n".join((p.extract_text() or "") for p in reader.pages)
            years = sorted({int(y) for y in _YEAR.findall(text)})
            return {"kind": "pdf", "pages": len(reader.pages), "text_chars": len(text),
                    "text_extractable": len(text.strip()) > 0,
                    "years_min": years[0] if years else None, "years_max": years[-1] if years else None}
    except Exception as exc:  # noqa: BLE001
        return {"kind": "unknown", "error": f"{type(exc).__name__}: {exc}"}
    return {"kind": "other", "size_bytes": len(payload)}


# ---- coverage derived ONLY from acquired artifacts (names read from inside the archives) ----
_BASIN_TOKENS = (
    ("Ebro", "Ebro"), ("Duero", "Duero"), ("Tajo", "Tajo"), ("Guadalquivir", "Guadalquivir"),
    ("Cantabrico", "Cantábrico"), ("Cantábrico", "Cantábrico"), ("MinoSil", "Miño-Sil"),
    ("Miño-Sil", "Miño-Sil"), ("MiñoSil", "Miño-Sil"), ("España", "España (total)"), ("Espana", "España (total)"),
)
_DATE8 = re.compile(r"(?<!\d)(20[12]\d)(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])(?!\d)")


def hydrological_year(date_iso: str) -> str:
    y, m = int(date_iso[:4]), int(date_iso[5:7])
    start = y if m >= 10 else y - 1
    return f"{start}-{start + 1}"


def member_date(name: str) -> str | None:
    """yyyymmdd literally present in a member/archive name; other digit runs are not interpreted."""
    match = _DATE8.search(name)
    return f"{match.group(1)}-{match.group(2)}-{match.group(3)}" if match else None


def member_basin(name: str) -> str | None:
    for token, basin in _BASIN_TOKENS:
        if token in name:
            return basin
    return None


def build_coverage(manifest: dict) -> dict:
    """Counts per category, basin and hydrological year computed from acquired report archives only."""
    cats: dict[str, int] = {}
    years: dict[str, dict] = {}
    basins: dict[str, int] = {}
    undated_members = 0
    total_members = 0
    for e in manifest["entries"]:
        if e["status"] != "ACQUIRED":
            continue
        cats[e["evidence_category"]] = cats.get(e["evidence_category"], 0) + 1
        if e["evidence_category"] != "DERIVED_REPORT":
            continue
        for mem in (e.get("parse_summary") or {}).get("members", []):
            if not mem["name"].lower().endswith(".pdf"):
                continue
            total_members += 1
            date = member_date(mem["name"]) or member_date(unquote(e["source_url"]).replace(" ", "_"))
            basin = member_basin(mem["name"])
            if basin:
                basins[basin] = basins.get(basin, 0) + 1
            if not date:
                undated_members += 1
                continue
            y = years.setdefault(hydrological_year(date), {"pdf_members": 0, "dates": set(), "basins": set()})
            y["pdf_members"] += 1
            y["dates"].add(date)
            if basin:
                y["basins"].add(basin)
    out_years = {
        k: {"pdf_members": v["pdf_members"], "distinct_report_dates": len(v["dates"]),
            "first_date": min(v["dates"]), "last_date": max(v["dates"]), "basins": sorted(v["basins"])}
        for k, v in sorted(years.items())
    }
    return {"schema_version": "erhin-historical-coverage/1", "acquired_by_category": dict(sorted(cats.items())),
            "weekly_report_pdf_members": total_members, "members_without_literal_date": undated_members,
            "pdf_members_by_basin": dict(sorted(basins.items())), "by_hydrological_year": out_years,
            "values_parsed": False,
            "note": "Counts of archived report PDFs, not of observations. Numeric content of the weekly ASTER PDFs and "
                    "VAFN chart PDFs (image-only) is not parsed into series in this revision."}
