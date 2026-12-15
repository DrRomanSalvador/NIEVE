from app.mapa_erhin_basin_historicals import parse_aster_basin_report_text


REPORT = """
PROGRAMA ERHIN CUANTIFICACIÓN DE LOS RECURSOS HÍDRICOS ACUMULADOS EN FORMA DE NIEVE
Confederación Hidrográfica del Ebro
Cuenca: Gállego en embalse de Búbal
Código: A.I.5/II
Superficie (km²): 296,4
Cota Media (m): 1.956
Cota Inicio Nieve (m): 1.200
Fecha: 14/03/2014
VAFN (hm³): 264,6
Superficie Innivada (km²): 229,2
% Superficie Innivada: 77,3
Densidad relativa media (%): 0,4
Fuente de información: Modelo hidrológico ASTER Mediciones de campo Imágenes satélite
Cuenca: Aragón en embalse de Yesa
Código: A.I.3/II
Superficie (km²): 2.185,8
Cota Media (m): 1.314
Cota Inicio Nieve (m): 1.600
Fecha: 14/03/2014
VAFN (hm³): 350,8
Superficie Innivada (km²): 367,1
% Superficie Innivada: 16,8
Densidad relativa media (%): 0,4
"""


def test_aster_basin_parser_extracts_separate_gallego_and_aragon_outputs():
    result = parse_aster_basin_report_text(REPORT)
    assert len(result) == 2
    gallego, aragon = result
    assert "gallego" in gallego["basin"]
    assert gallego["report_date"] == "2014-03-14"
    assert gallego["vafn_hm3"] == 264.6
    assert gallego["snow_covered_area_km2"] == 229.2
    assert gallego["snow_covered_percent"] == 77.3
    assert aragon["vafn_hm3"] == 350.8
    assert aragon["measurement_scale"] == "BASIN"


def test_aster_basin_parser_preserves_nd_as_missing_not_zero():
    text = REPORT.replace("VAFN (hm³): 264,6", "VAFN (hm³): ND")
    result = parse_aster_basin_report_text(text)
    assert result[0]["vafn_hm3"] is None


def test_erhin_basin_historicals_api_returns_modelled_basin_summaries(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main

    async def fake_series(max_reports=50):
        return {"status": "AVAILABLE", "source_id": "MAPA_ERHIN_BASIN_HISTORICALS",
                "reports_parsed": 1, "reports": [{"basin_summaries": [
                    {"basin": "Gállego en embalse de Búbal", "vafn_hm3": 264.6}
                ]}]}

    monkeypatch.setattr(main, "fetch_erhin_basin_historical_series", fake_series)
    response = TestClient(main.app).get("/api/v1/observations/erhin/basin-historicals?max_reports=50")
    assert response.status_code == 200
    assert response.json()["source_id"] == "MAPA_ERHIN_BASIN_HISTORICALS"
