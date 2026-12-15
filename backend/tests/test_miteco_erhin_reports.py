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
