from app.miteco_erhin_reports import parse_miteco_erhin_ebro_text, parse_miteco_erhin_ebro_pdf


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

    async def fake_reports(max_reports=21):
        return {"status":"AVAILABLE","source_id":"MITECO_ERHIN_EBRO_BHS_2025_2026",
                "reports_parsed":1,"reports":[{"basin_summaries":[
                    {"basin":"Gallego En Embalse De Bubal","vafn_hm3":43.83}
                ]}]}

    monkeypatch.setattr(main,"fetch_miteco_erhin_ebro_weekly_reports",fake_reports)
    response=TestClient(main.app).get("/api/v1/observations/erhin/ebro-weekly?max_reports=21")
    assert response.status_code==200
    assert response.json()["source_id"]=="MITECO_ERHIN_EBRO_BHS_2025_2026"


def test_miteco_historical_index_discovers_all_season_pages_and_zip_archives():
    from app.miteco_erhin_reports import (
        HISTORICAL_INDEX_URL, _miteco_year_pages, _miteco_archive_links
    )
    index = """
      <a href="/es/agua/temas/evaluacion-de-los-recursos-hidricos/erhin/datos-interes/erhin-informes-evolucion-recursos-nivales-2025-2026.html">2025-2026</a>
      <a href="/es/agua/temas/evaluacion-de-los-recursos-hidricos/erhin/datos-interes/erhin-informes-evolucion-recursos-nivales-2024-2025.html">2024-2025</a>
      <a href="https://example.test/erhin-informes-evolucion-recursos-nivales-2023-2024.html">external</a>
    """
    pages = _miteco_year_pages(index, HISTORICAL_INDEX_URL)
    assert [page["hydrological_year"] for page in pages] == ["2025-2026", "2024-2025"]
    page_url = pages[1]["url"]
    archives = _miteco_archive_links(
        '<a href="/content/dam/miteco/es/agua/informesnivales_20250603.zip">ZIP</a>'
        '<a href="/content/dam/miteco/es/agua/ERHIN_Ebro_ASTER_21.pdf">PDF</a>',
        page_url, "2024-2025"
    )
    assert {item["archive_type"] for item in archives} == {"ZIP", "PDF"}
    assert all(item["hydrological_year"] == "2024-2025" for item in archives)


def test_miteco_zip_parser_never_extracts_path_traversal_members():
    from io import BytesIO
    from zipfile import ZipFile
    from pypdf import PdfWriter
    from app.miteco_erhin_reports import parse_miteco_erhin_zip

    pdf = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.write(pdf)
    archive_bytes = BytesIO()
    with ZipFile(archive_bytes, "w") as zipped:
        zipped.writestr("reports/blank.pdf", pdf.getvalue())
        zipped.writestr("../escape.pdf", pdf.getvalue())
    archive = {
        "hydrological_year": "2024-2025",
        "year_page_url": "https://www.miteco.gob.es/year.html",
        "archive_url": "https://www.miteco.gob.es/reports.zip",
        "file_name": "reports.zip",
    }
    reports = parse_miteco_erhin_zip(archive_bytes.getvalue(), archive)
    assert len(reports) == 1
    assert reports[0]["pdf_member"] == "reports/blank.pdf"
    assert reports[0]["status"] == "UNPARSED"
    assert reports[0]["error_code"] == "ValueError"


def test_miteco_historical_archive_api_exposes_seasonal_report_results(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main

    async def fake_archive(max_year_pages=8, max_archives=60):
        return {
            "status": "PARTIAL",
            "source_id": "MITECO_ERHIN_HISTORICAL_REPORT_ARCHIVE_2018_2026",
            "years_discovered": ["2025-2026", "2024-2025"],
            "reports_parsed": 1,
            "reports": [{"hydrological_year": "2025-2026", "basin_summaries": [
                {"basin": "Gallego En Embalse De Bubal", "vafn_hm3": 43.83}
            ]}],
        }

    monkeypatch.setattr(main, "fetch_miteco_erhin_historical_archive", fake_archive)
    response = TestClient(main.app).get("/api/v1/observations/erhin/historical-archive?max_year_pages=8&max_archives=60")
    assert response.status_code == 200
    assert response.json()["source_id"] == "MITECO_ERHIN_HISTORICAL_REPORT_ARCHIVE_2018_2026"
    assert response.json()["years_discovered"] == ["2025-2026", "2024-2025"]
