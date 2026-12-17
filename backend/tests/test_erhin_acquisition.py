import hashlib
from datetime import datetime, timezone

import httpx

from app import erhin_acquisition as acq

NOW = lambda: datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)  # noqa: E731
PDF = b"%PDF-1.4 fixture"
HOST = "https://www.miteco.gob.es"


def make_client(robots_status=200, robots="User-agent: *\nCrawl-delay: 10\nDisallow: /*?", extra=None, big=False):
    page = f'<a href="/content/dam/x/informes-2020.pdf">r</a><a href="/content/dam/x/lyr-pertigas.zip">z</a><a href="/es/agua/temas/evaluacion-de-los-recursos-hidricos/erhin/datos-interes/y.html">y</a><a href="https://evil.example/a.pdf">e</a>'
    hits = []

    def handler(req: httpx.Request) -> httpx.Response:
        hits.append(str(req.url))
        if req.url.path == "/robots.txt":
            return httpx.Response(robots_status, text=robots)
        if req.url.path.endswith(".html"):
            return httpx.Response(200, text=page, headers={"content-type": "text/html"})
        if req.url.path.endswith(".pdf"):
            return httpx.Response(200, content=(b"x" * 1000 if big else PDF), headers={"content-type": "application/pdf"})
        if req.url.path.endswith(".zip"):
            return httpx.Response(200, content=PDF)  # identical bytes -> dedup
        return httpx.Response(404)

    return httpx.Client(transport=httpx.MockTransport(handler), headers={"User-Agent": acq.USER_AGENT}), hits


def run(tmp_path, **kw):
    client, hits = make_client(**{k: v for k, v in kw.items() if k in ("robots_status", "robots", "big")})
    m = acq.acquire(tmp_path, client=client, sleep=lambda s: None, now=NOW, **{k: v for k, v in kw.items() if k.startswith("max_")})
    return m, hits


def test_acquires_documents_with_sha256_and_immutable_raw(tmp_path):
    m, _ = run(tmp_path)
    docs = [e for e in m["entries"] if e["kind"] == "document"]
    assert len(docs) == 2
    pdf = next(e for e in docs if e["url"].endswith(".pdf"))
    assert pdf["sha256"] == hashlib.sha256(PDF).hexdigest()
    assert pdf["size_bytes"] == len(PDF)
    assert pdf["retrieved_at"] == "2026-12-17T12:00:00Z"
    assert (tmp_path / pdf["raw_path"]).read_bytes() == PDF
    assert pdf["evidence_class"] == "DERIVED_REPORT"
    assert next(e for e in docs if e["url"].endswith(".zip"))["evidence_class"] == "CARTOGRAPHIC_INVENTORY"


def test_offsite_links_are_not_followed(tmp_path):
    m, hits = run(tmp_path)
    assert not any("evil.example" in h for h in hits)


def test_idempotent_manifest_and_duplicate_bytes_flagged(tmp_path):
    a, _ = run(tmp_path)
    b, _ = run(tmp_path)
    assert a == b
    assert a["summary"]["unique_sha256"] == 2
    assert sum(1 for e in a["entries"] if e.get("duplicate_of")) >= 1
    assert "NONE" in a["summary"]["completeness_claim"]


def test_robots_unreachable_fails_closed(tmp_path):
    m, hits = run(tmp_path, robots_status=503)
    assert m["summary"]["documents_acquired"] == 0
    assert all(e["status"] == "BLOCKED" and e["block_reason"] == "ROBOTS_HTTP_503" for e in m["entries"])
    assert not any(h.endswith(".pdf") or h.endswith(".html") for h in hits)


def test_robots_disallow_respected(tmp_path):
    m, _ = run(tmp_path, robots="User-agent: *\nDisallow: /content/")
    docs = [e for e in m["entries"] if e["kind"] == "document"]
    assert docs and all(e["block_reason"] == "ROBOTS_DISALLOWED" for e in docs)
    assert m["summary"]["catalogue_pages_acquired"] > 0


def test_size_cap_refuses_truncated_download(tmp_path):
    m, _ = run(tmp_path, big=True, max_bytes=600)
    pdf = next(e for e in m["entries"] if e["url"].endswith(".pdf"))
    assert pdf["status"] == "TRUNCATED_REFUSED" and "sha256" not in pdf


def test_doc_cap_is_reported_not_silent(tmp_path):
    m, _ = run(tmp_path, max_docs=1)
    assert any(e["status"] == "NOT_ATTEMPTED" for e in m["entries"])
    assert m["summary"]["documents_blocked_or_not_acquired"] == 1


def test_link_helpers():
    assert acq.is_document("https://gis.miteco.gob.es/descargas/app/DescargaFichero?f=gml-pertigas_erhin.zip")
    assert not acq.is_document(HOST + "/es/a.html")
    assert acq.classify(HOST + "/x/estimacion-vafn-filomena.pdf") == "MODEL_OUTPUT"


def test_profile_distinguishes_text_graphic_and_archive():
    import io, zipfile
    from pypdf import PdfWriter
    w = PdfWriter(); w.add_blank_page(100, 100); b = io.BytesIO(); w.write(b)
    assert acq.profile_document(b.getvalue(), "x.pdf")["parse_status"] == "GRAPHIC_ONLY"
    zb = io.BytesIO()
    with zipfile.ZipFile(zb, "w") as z:
        z.writestr("a.pdf", b"x")
    prof = acq.profile_document(zb.getvalue(), "x.zip")
    assert prof["parse_status"] == "ARCHIVE_LISTED" and prof["members"] == 1
    assert acq.profile_document(b"junk", "x")["parse_status"] == "UNPARSED"


def test_committed_manifest_counts_derive_from_entries():
    import json, re
    from pathlib import Path
    m = json.loads((Path(__file__).resolve().parents[2] / "data" / "erhin_acquisition_manifest.json").read_text())
    acquired = [e for e in m["entries"] if e["status"] == "ACQUIRED"]
    docs = [e for e in acquired if e["kind"] == "document"]
    assert m["summary"]["documents_acquired"] == len(docs)
    assert m["summary"]["unique_sha256"] == len({e["sha256"] for e in acquired})
    assert m["summary"]["bytes_acquired"] == sum(e["size_bytes"] for e in acquired)
    assert all(re.fullmatch(r"[0-9a-f]{64}", e["sha256"]) for e in acquired)
    gis = [e for e in m["entries"] if "gis.miteco.gob.es" in e["url"] and e["kind"] == "document"]
    assert gis and all(e["status"] == "BLOCKED" and e["block_reason"].startswith("ROBOTS_UNVERIFIED") for e in gis)
    assert "NONE" in m["summary"]["completeness_claim"]
