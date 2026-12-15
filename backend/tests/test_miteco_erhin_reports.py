from app.miteco_erhin_reports import (
    parse_miteco_erhin_ebro_text, parse_miteco_erhin_ebro_pdf,
    discover_miteco_erhin_season_pages, discover_miteco_erhin_archive_urls,
    parse_miteco_erhin_ebro_zip,
)


REPORT = """
EVOLUCION DE LA RESERVA DE NIEVE
Fecha del informe: 25/05/2026
GALLEGO EN EMBALSE DE BUBAL
Fecha: 25/05/2026
Cota de inicio de nieve (m): 2174,00
Superficie total innivada (km2): 86,11
Altura equivalente de agua media (mm): 509,01
Volumen de agua en forma de nieve (hm3): 43,83
ARAGON EN EMBALSE DE YESA
Fecha: 25/05/2026
Cota de inicio de nieve (m): 1818,00
Superficie total innivada (km2): 47,45
Altura equivalente de agua media (mm): 294,51
Volumen de agua en forma de nieve (hm3): 13,97
"""


def test_miteco_erhin_text_parser_extracts_multiple_basin_summaries():
    result = parse_miteco_erhin_ebro_text(REPORT)
    assert result["status"] == "PARSED"
    assert len(result["basin_summaries"]) == 2
    gallego, aragon = result["basin_summaries"]
    assert gallego["basin"] == "Gallego En Embalse De Bubal"
    assert gallego["report_date"] == "2026-05-25"
    assert gallego["snowline_elevation_m"] == 2174.0
    assert gallego["snow_covered_area_km2"] == 86.11
    assert gallego["mean_water_equivalent_mm"] == 509.01
    assert gallego["vafn_hm3"] == 43.83
    assert aragon["vafn_hm3"] == 13.97
    assert gallego["measurement_scale"] == "BASIN"


def test_miteco_erhin_text_parser_preserves_missing_snowline_as_null_and_real_zero():
    text = REPORT.replace("Cota de inicio de nieve (m): 2174,00", "Cota de inicio de nieve (m): Dato no disponible")
    text = text.replace("Superficie total innivada (km2): 86,11", "Superficie total innivada (km2): 0,00")
    result = parse_miteco_erhin_ebro_text(text)
    gallego = result["basin_summaries"][0]
    assert gallego["snowline_elevation_m"] is None
    assert gallego["snow_covered_area_km2"] == 0.0


def test_miteco_erhin_pdf_parser_rejects_non_pdf_bytes():
    import pytest
    with pytest.raises(ValueError, match="invalid_or_oversized"):
        parse_miteco_erhin_ebro_pdf(b"not a pdf")


def test_miteco_erhin_weekly_api_returns_historical_basin_reports(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main

    async def fake_reports(max_reports=300):
        return {"status":"AVAILABLE","source_id":"MITECO_ERHIN_HISTORICAL_REPORT_ARCHIVE_2018_2026",
                "reports_parsed":1,"reports":[{"basin_summaries":[
                    {"basin":"Gallego En Embalse De Bubal","vafn_hm3":43.83}
                ]}]}

    monkeypatch.setattr(main,"fetch_miteco_erhin_ebro_weekly_reports",fake_reports)
    response=TestClient(main.app).get("/api/v1/observations/erhin/ebro-weekly?max_reports=300")
    assert response.status_code==200
    assert response.json()["source_id"]=="MITECO_ERHIN_HISTORICAL_REPORT_ARCHIVE_2018_2026"



def test_miteco_archive_index_discovers_all_public_seasons_and_zip_reports():
    root = """
    <a href="/es/agua/temas/evaluacion-de-los-recursos-hidricos/erhin/datos-interes/erhin-informes-evolucion-recursos-nivales-2025-2026.html">2025-26</a>
    <a href="/es/agua/temas/evaluacion-de-los-recursos-hidricos/erhin/datos-interes/erhin-informes-evolucion-recursos-nivales-2024-2025.html">2024-25</a>
    <a href="https://evil.example/erhin-informes-evolucion-recursos-nivales-2023-2024.html">evil</a>
    """
    seasons = discover_miteco_erhin_season_pages(root)
    assert [item["hydrological_year"] for item in seasons] == ["2025-2026", "2024-2025"]
    page = """
    <a href="/content/dam/miteco/es/agua/temas/evaluacion-de-los-recursos-hidricos/ERHIN/datos-interes/informes-2025-2026/Informes%20nivales%2020260106.zip">6 enero</a>
    <a href="https://evil.example/steal.zip">evil</a>
    """
    urls = discover_miteco_erhin_archive_urls(
        page,
        page_url="https://www.miteco.gob.es/es/agua/temas/evaluacion-de-los-recursos-hidricos/erhin/datos-interes/erhin-informes-evolucion-recursos-nivales-2025-2026.html",
    )
    assert len(urls) == 1
    assert urls[0].endswith("Informes%20nivales%2020260106.zip")
    legacy = """
    <a href="/content/dam/miteco/es/agua/temas/evaluacion-de-los-recursos-hidricos/informesnivales_201906_tcm30-501928.zip">2018-19</a>
    """
    legacy_urls = discover_miteco_erhin_archive_urls(
        legacy,
        page_url="https://www.miteco.gob.es/es/agua/temas/evaluacion-de-los-recursos-hidricos/erhin/datos-interes/erhin-informes-evolucion-recursos-nivales-2018-2019.html",
    )
    assert len(legacy_urls) == 1
    assert legacy_urls[0].endswith("informesnivales_201906_tcm30-501928.zip")
    legacy = """
    <a href="/content/dam/miteco/es/agua/temas/evaluacion-de-los-recursos-hidricos/informesnivales_201906_tcm30-501928.zip">2018-19</a>
    """
    legacy_urls = discover_miteco_erhin_archive_urls(
        legacy,
        page_url="https://www.miteco.gob.es/es/agua/temas/evaluacion-de-los-recursos-hidricos/erhin/datos-interes/erhin-informes-evolucion-recursos-nivales-2018-2019.html",
    )
    assert len(legacy_urls) == 1
    assert legacy_urls[0].endswith("informesnivales_201906_tcm30-501928.zip")


def test_miteco_zip_parser_extracts_only_validated_ebro_pdf_summaries(monkeypatch):
    from io import BytesIO
    from zipfile import ZipFile
    import app.miteco_erhin_reports as module

    archive_bytes = BytesIO()
    with ZipFile(archive_bytes, "w") as archive:
        archive.writestr("Ebro/Informe_Ebro.pdf", b"%PDF-1.4 fixture")
        archive.writestr("Duero/Informe_Duero.pdf", b"%PDF-1.4 fixture")
        archive.writestr("README.txt", "not a report")

    def fake_parse(payload):
        return {
            "status": "PARSED",
            "pdf_sha256": "a" * 64,
            "basin_summaries": [{"basin": "Gallego En Embalse De Bubal", "vafn_hm3": 43.83}],
        }

    monkeypatch.setattr(module, "parse_miteco_erhin_ebro_pdf", fake_parse)
    result = parse_miteco_erhin_ebro_zip(archive_bytes.getvalue())
    assert result["status"] == "PARSED"
    assert result["pdf_members_seen"] == 2
    assert result["pdf_reports_parsed"] == 2
    assert result["basin_summaries"][0]["basin"] == "Gallego En Embalse De Bubal"
    assert result["measurement_scale"] == "BASIN"


def test_miteco_historical_archive_alias_uses_same_read_only_parser(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main

    async def fake_reports(max_reports=300):
        return {"status":"PARTIAL",
                "source_id":"MITECO_ERHIN_HISTORICAL_REPORT_ARCHIVE_2018_2026",
                "seasons_discovered":["2025-2026","2024-2025"],
                "reports_parsed":1,"reports":[]}

    monkeypatch.setattr(main,"fetch_miteco_erhin_ebro_weekly_reports",fake_reports)
    response=TestClient(main.app).get("/api/v1/observations/erhin/historical-archive?max_reports=300")
    assert response.status_code==200
    assert response.json()["source_id"]=="MITECO_ERHIN_HISTORICAL_REPORT_ARCHIVE_2018_2026"
    assert response.json()["seasons_discovered"]==["2025-2026","2024-2025"]


def test_miteco_robots_policy_blocks_disallowed_archive_paths():
    from urllib.robotparser import RobotFileParser
    from app.miteco_erhin_reports import _robots_allowed

    robots = RobotFileParser()
    robots.parse(["User-agent: *", "Disallow: /content/dam/miteco/"])
    assert not _robots_allowed(robots, "https://www.miteco.gob.es/content/dam/miteco/report.zip")
    assert _robots_allowed(robots, "https://www.miteco.gob.es/es/agua/temas/erhin/datos-interes.html")


def test_legacy_2011_2014_archive_discovery_is_robots_aware_and_host_restricted(monkeypatch):
    import asyncio
    import app.miteco_erhin_reports as module

    class FakeResponse:
        status_code = 200
        content = b"<html>legacy portal</html>"
        text = (
            '<a href="/app/publicaciones/rev_numero.asp?codrevista=ERNE&numrevista=2012">Informe 2012</a>'
            '<a href="/content/dam/miteco/es/agua/temas/evaluacion-de-los-recursos-hidricos/informesnivales/ERHIN_2012.pdf">PDF 2012</a>'
            '<a href="https://example.com/other.pdf">External</a>'
        )
        url = module.LEGACY_PORTAL_URL

        def raise_for_status(self):
            return None

    class FakeClient:
        def __init__(self, *args, **kwargs):
            self.calls = 0

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def get(self, url):
            self.calls += 1
            if url == module.LEGACY_ROBOTS_URL:
                return type("Robots", (), {
                    "text": "User-agent: *\nAllow: /app/publicaciones/\nAllow: /content/dam/miteco/\n",
                    "raise_for_status": lambda self: None,
                })()
            return FakeResponse()

    monkeypatch.setattr(module.httpx, "AsyncClient", FakeClient)
    result = asyncio.run(module.discover_miteco_erhin_legacy_archive(force_refresh=True))
    assert result["status"] == "AVAILABLE"
    assert result["links_found"] == 2
    assert result["links_returned"] == 2
    assert result["links_truncated"] is False
    assert result["direct_report_files_found"] == 1
    assert all("example.com" not in item["url"] for item in result["links"])


def test_legacy_2011_2014_archive_fails_closed_when_robots_disallows_portal(monkeypatch):
    import asyncio
    import app.miteco_erhin_reports as module

    class FakeResponse:
        text = "User-agent: *\nDisallow: /app/publicaciones/\n"
        def raise_for_status(self):
            return None

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return None
        async def get(self, url):
            return FakeResponse()

    monkeypatch.setattr(module.httpx, "AsyncClient", FakeClient)
    result = asyncio.run(module.discover_miteco_erhin_legacy_archive(force_refresh=True))
    assert result["status"] == "ROBOTS_DISALLOW"
    assert result["links"] == []


def test_legacy_archive_api_exposes_robots_gated_discovery(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main

    async def fake_discover():
        return {
            "status": "AVAILABLE",
            "source_id": "MITECO_ERHIN_WEEKLY_ARCHIVE_2011_2014",
            "links_found": 1,
            "direct_report_files_found": 1,
            "links": [{"title": "ERHIN report", "url": "https://origin.miteco.gob.es/app/publicaciones/report.pdf", "kind": "DIRECT_REPORT"}],
        }

    monkeypatch.setattr(main, "discover_miteco_erhin_legacy_archive", fake_discover)
    response = TestClient(main.app).get("/api/v1/observations/erhin/legacy-archive")
    assert response.status_code == 200
    assert response.json()["links"][0]["kind"] == "DIRECT_REPORT"


def test_historical_archive_api_rejects_more_than_three_hundred_reports():
    from fastapi.testclient import TestClient
    from app.main import app

    response = TestClient(app).get("/api/v1/observations/erhin/historical-archive?max_reports=301")
    assert response.status_code == 422


def test_miteco_archive_cap_is_reported_and_never_claimed_complete(monkeypatch):
    import asyncio
    import app.miteco_erhin_reports as module

    season_url = module.INDEX_URL
    archive_base = "https://www.miteco.gob.es/content/dam/miteco/es/agua/temas/evaluacion-de-los-recursos-hidricos/ERHIN/datos-interes/informes-2025-2026/"
    archive_urls = [archive_base + "report-1.zip", archive_base + "report-2.zip"]

    class FakeResponse:
        def __init__(self, url, text="", content=b""):
            self.url = url
            self.text = text
            self.content = content
        def raise_for_status(self):
            return None

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return None
        async def get(self, url):
            if url == module.ROBOTS_URL:
                return FakeResponse(url, text="User-agent: *\nAllow: /\n")
            if url == module.ROOT_INDEX_URL:
                return FakeResponse(url, text=f'<a href="{season_url}">2025-2026</a>')
            if url == season_url:
                links = "".join(f'<a href="{item}">report</a>' for item in archive_urls)
                return FakeResponse(url, text=links)
            if url in archive_urls:
                return FakeResponse(url, content=b"PK-fixture")
            raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(module.httpx, "AsyncClient", FakeClient)
    monkeypatch.setattr(module, "parse_miteco_erhin_ebro_zip", lambda payload: {
        "status": "PARSED",
        "reports": [{"status": "PARSED", "basin_summaries": [{"basin": "Gallego", "vafn_hm3": 1.0}]}],
        "basin_summaries": [{"basin": "Gallego", "vafn_hm3": 1.0}],
    })
    result = asyncio.run(module.fetch_miteco_erhin_ebro_weekly_reports(max_reports=1, force_refresh=True))
    assert result["archives_found"] == 2
    assert result["archives_selected"] == 1
    assert result["archives_not_selected_due_to_limit"] == 1
    assert result["archives_processed"] == 1
    assert result["status"] == "PARTIAL"


def test_legacy_historicals_fetch_only_public_files_and_report_cap(monkeypatch):
    import asyncio
    import app.miteco_erhin_reports as module

    files = [
        {"title": "ERHIN 2011 PDF", "url": "https://origin.miteco.gob.es/app/publicaciones/one.pdf", "kind": "DIRECT_REPORT"},
        {"title": "ERHIN 2012 ZIP", "url": "https://origin.miteco.gob.es/app/publicaciones/two.zip", "kind": "DIRECT_REPORT"},
    ]
    async def fake_discovery(force_refresh=False):
        return {
            "status": "AVAILABLE",
            "direct_report_files": files,
            "direct_report_files_found": 2,
            "links": files,
        }

    class FakeResponse:
        def __init__(self, url, text="", content=b""):
            self.url = url
            self.text = text
            self.content = content
        def raise_for_status(self):
            return None

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return None
        async def get(self, url):
            if url == module.LEGACY_ROBOTS_URL:
                return FakeResponse(url, text="User-agent: *\nAllow: /app/publicaciones/\n")
            if url.endswith("one.pdf"):
                return FakeResponse(url, content=b"%PDF-fixture")
            if url.endswith("two.zip"):
                return FakeResponse(url, content=b"PK-fixture")
            raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(module, "discover_miteco_erhin_legacy_archive", fake_discovery)
    monkeypatch.setattr(module.httpx, "AsyncClient", FakeClient)
    monkeypatch.setattr(module, "parse_miteco_erhin_ebro_pdf", lambda payload: {
        "status": "PARSED",
        "basin_summaries": [{"basin": "Gallego", "vafn_hm3": 3.2}],
    })
    result = asyncio.run(module.fetch_miteco_erhin_legacy_historicals(max_reports=1, force_refresh=True))
    assert result["status"] == "PARTIAL"
    assert result["files_discovered"] == 2
    assert result["files_selected"] == 1
    assert result["files_not_selected_due_to_limit"] == 1
    assert result["files_parsed"] == 1
    assert result["basin_summaries"][0]["basin"] == "Gallego"


def test_legacy_historicals_api_exposes_parsed_report_summary(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main

    async def fake_historicals(max_reports=100):
        return {
            "status": "AVAILABLE",
            "source_id": "MITECO_ERHIN_WEEKLY_ARCHIVE_2011_2014",
            "files_processed": 1,
            "basin_summaries": [{"basin": "Gallego", "vafn_hm3": 3.2}],
        }

    monkeypatch.setattr(main, "fetch_miteco_erhin_legacy_historicals", fake_historicals)
    response = TestClient(main.app).get("/api/v1/observations/erhin/legacy-historicals?max_reports=100")
    assert response.status_code == 200
    assert response.json()["basin_summaries"][0]["vafn_hm3"] == 3.2
