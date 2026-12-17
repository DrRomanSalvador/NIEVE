"""Acquisition contract: robots fail-closed, classification, checksums, idempotent summaries."""
import io
import json
import zipfile
from pathlib import Path

from app import erhin_historical_acquisition as acq

ROOT = Path(__file__).resolve().parents[2]
ROBOTS = "User-agent: *\nCrawl-delay: 10\nDisallow: /*?\n"


def gate(status=200, text=ROBOTS, boom=False):
    def fetch(url):
        if boom:
            raise TimeoutError("timeout")
        return status, text
    return acq.RobotsGate(fetch)


def test_robots_fail_closed_on_timeout_and_http_error():
    ok, why = gate(boom=True).check("https://www.miteco.gob.es/a.pdf")
    assert not ok and why.startswith("ROBOTS_UNVERIFIED")
    ok, why = gate(status=503, text="").check("https://www.miteco.gob.es/a.pdf")
    assert not ok and "503" in why


def test_robots_query_string_disallowed_and_delay_honoured():
    g = gate()
    assert g.check("https://www.miteco.gob.es/a.pdf") == (True, "OK")
    ok, why = g.check("https://www.miteco.gob.es/x?f=1")
    assert not ok and "ROBOTS_DISALLOWED" in why
    assert g.crawl_delay("www.miteco.gob.es") == 10.0


def test_link_extraction_and_filters():
    html = '<a href="/content/dam/x/Informes%20nivales.zip">z</a><a href="mailto:a@b">m</a><a href="/es/agua/erhin/x.html">p</a><a href="https://evil.example/a.pdf">e</a>'
    links = acq.extract_links(html, "https://www.miteco.gob.es/es/a.html")
    docs = [u for u in links if acq.is_document_url(u)]
    assert docs == ["https://www.miteco.gob.es/content/dam/x/Informes%20nivales.zip"]
    assert acq.is_catalog_page("https://www.miteco.gob.es/es/agua/erhin/x.html")
    assert not acq.is_catalog_page("https://www.miteco.gob.es/en/agua/erhin/x.html")
    assert not acq.is_catalog_page("https://www.miteco.gob.es/es/agua/erhin/x.html?a=1")


def test_category_separation_never_mixes_model_and_inventory():
    assert acq.classify("https://x/vafn-pirineos-serie-1987-2021.pdf") == "MODELLED_ASTER_VAFN"
    assert acq.classify("https://x/modelo-hidrologico-aster.pdf") == "MODELLED_ASTER_VAFN"
    assert acq.classify("https://x/lyr-Telenivometros_ETRS89.zip") == "CARTOGRAPHIC_INVENTORY"
    assert acq.classify("https://x/memoria-trabajos-teledeteccion-2019-2020.pdf") == "SATELLITE_REMOTE_SENSING"
    assert acq.classify("https://x/Informesnivales20250114.zip") == "DERIVED_REPORT"
    assert acq.classify("https://x/informes15dediciembrede2020_tcm30-520425.zip") == "DERIVED_REPORT"
    assert acq.classify("https://x/Informes%20nivales_20260210.zip") == "DERIVED_REPORT"
    assert acq.classify("https://x/cartografiado-georradar-glaciar-maladeta.pdf") == "GLACIER_MONITORING"
    assert acq.classify("https://x/triptico-resumen-erhin.pdf") == "PROGRAM_DOCUMENTATION"
    assert acq.classify("https://x/other.pdf") == "UNCLASSIFIED_DOCUMENT"


def test_period_hint_only_when_literal():
    assert acq.period_hint("https://x/vafn-pirineos-serie-1987-2021.pdf") == "1987-2021"
    assert acq.period_hint("https://x/other.pdf") is None


def test_checksum_and_entry_blocker_has_no_hash():
    data = b"abc"
    e = acq.manifest_entry(url="https://x/a.pdf", status="ACQUIRED", retrieved_at="2026-12-17T00:00:00Z", payload=data)
    assert e["sha256"] == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    assert e["size_bytes"] == 3 and e["schema_version"] == acq.SCHEMA_VERSION
    b = acq.manifest_entry(url="https://x/a.pdf", status="BLOCKED", retrieved_at="t", blocker="ROBOTS_UNVERIFIED")
    assert b["sha256"] is None and b["size_bytes"] is None


def test_zip_summary_is_deterministic():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("a.pdf", b"%PDF-")
    s1 = acq.summarise_document(buf.getvalue(), "r.zip")
    s2 = acq.summarise_document(buf.getvalue(), "r.zip")
    assert s1 == s2 and s1["member_count"] == 1 and s1["members"][0]["sha256"] == acq.sha256_hex(b"%PDF-")


def test_corrupt_pdf_reported_not_hidden():
    assert "error" in acq.summarise_document(b"%PDF-garbage", "x.pdf")


def test_committed_manifest_is_consistent_with_its_counts():
    path = ROOT / "data/erhin_historical_acquisition_manifest.json"
    if not path.exists():
        return
    m = json.loads(path.read_text())
    assert m["summary"] == acq.summarise(m["entries"])
    seen = set()
    for e in m["entries"]:
        assert e["source_url"] not in seen
        seen.add(e["source_url"])
        if e["status"] == "ACQUIRED":
            assert len(e["sha256"]) == 64 and e["size_bytes"] > 0
        else:
            assert e["sha256"] is None and e["blocker"]


def test_coverage_dates_and_basins_only_from_literal_names():
    assert acq.member_date("20240116_ERHIN_Ebro_ASTER.pdf") == "2024-01-16"
    assert acq.member_date("200126_x.pdf") is None
    assert acq.hydrological_year("2024-01-16") == "2023-2024"
    assert acq.hydrological_year("2024-10-01") == "2024-2025"
    assert acq.member_basin("x_ERHIN_ASTER_MiñoSil.pdf") == "Miño-Sil"
    assert acq.member_basin("x.pdf") is None


def test_committed_coverage_is_reproducible_from_manifest():
    mpath = ROOT / "data/erhin_historical_acquisition_manifest.json"
    cpath = ROOT / "data/erhin_historical_coverage.json"
    m = json.loads(mpath.read_text())
    c = json.loads(cpath.read_text())
    c.pop("derived_from_manifest_generated_at")
    assert c == json.loads(json.dumps(acq.build_coverage(m)))
