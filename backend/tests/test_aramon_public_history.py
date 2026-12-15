from datetime import datetime, timezone

from app.aramon_public_history import parse_aramon_report_text


REPORT = """
PARTE DE NIEVE DIARIO - FORMIGAL - PANTICOSA
Sábado, 26 de Diciembre de 2015
DATOS INFORMATIVOS a las 07:13 horas
TEMPERATURAS COTA 1500 MTS. (F): -1,0ºC VIENTO 1500 (F): 5 Km/h
COTA 1800 MTS. (F): 1,0ºC VIENTO 1800 (F): 5 Km/h
COTA 1900 MTS. (F): 3,0ºC VIENTO 1900 (F): 5 Km/h
VISIBILIDAD: Buena
RIESGO DE ALUDES: 1 Débil
PRECIPITACIONES: No
ESPESOR Y CALIDAD DE NIEVE
SABOCOS PETROSOS SEXTAS-TRES HOMBRES IZAS-SARRIOS ANAYET PORTALET
ESPESOR EN CM: 0-0 0-0 20-40 20-40 20-40 20-40
CALIDAD DE NIEVE - - Polvo-Dura Polvo-Dura Polvo-Dura Polvo-Dura
NÚMERO DE REMONTES ABIERTOS: 20 - CAPACIDAD DE REMONTES ACTUAL: 32545
Remonte Estado Remonte Estado Remonte Estado
TS. SALLENT A TS. CRESTAS A TQ. HUEGAS C
NÚMERO DE PISTAS PRINCIPALES ABIERTAS: 37 - KM ESQUIABLES TOTALES: 40 - KM ESQUIABLES FORMIGAL: 37 - KM ESQUIABLES PANTICOSA: 2
Pista Estado Pista Estado Pista Estado
SELVA C LANUZA C ESPELUNCIECHA A
PARKINGS
"""


def test_aramon_historical_report_parses_six_sector_ranges_and_operational_snapshot():
    result = parse_aramon_report_text(REPORT, retrieved_at=datetime(2026, 12, 15, tzinfo=timezone.utc))
    assert result["status"] == "PARSED"
    assert result["report_at_local"].startswith("2015-12-26T07:13:00")
    sectors = {item["sector"]: item for item in result["sectors"]}
    assert sectors["Sabocos"]["snow_depth_min_cm"] == 0
    assert sectors["Sabocos"]["snow_depth_max_cm"] == 0
    assert sectors["Anayet"]["snow_depth_min_cm"] == 20
    assert sectors["Anayet"]["snow_depth_max_cm"] == 40
    assert sectors["Anayet"]["snow_quality"] == "polvo-dura"
    assert result["operational_summary"]["open_lifts"] == 20
    assert result["operational_summary"]["open_main_pistes"] == 37
    assert result["operational_summary"]["skiable_km_panticosa"] == 2.0
    assert result["operational_summary"]["avalanche_risk_level"] == 1
    assert result["visibility_reported"] == "buena"
    assert result["weather_by_elevation"] == [
        {"elevation_m":1500,"temperature_c":-1.0,"wind_speed_kmh":5.0,
         "source_semantics":"HISTORICAL_OPERATOR_REPORTED_WEATHER_BY_ELEVATION"},
        {"elevation_m":1800,"temperature_c":1.0,"wind_speed_kmh":5.0,
         "source_semantics":"HISTORICAL_OPERATOR_REPORTED_WEATHER_BY_ELEVATION"},
        {"elevation_m":1900,"temperature_c":3.0,"wind_speed_kmh":5.0,
         "source_semantics":"HISTORICAL_OPERATOR_REPORTED_WEATHER_BY_ELEVATION"},
    ]
    assert [(item["name"],item["status_code"]) for item in result["lifts"]] == [
        ("TS. SALLENT","A"),("TS. CRESTAS","A"),("TQ. HUEGAS","C")
    ]
    assert [(item["name"],item["status_code"]) for item in result["pistes"]] == [
        ("SELVA","C"),("LANUZA","C"),("ESPELUNCIECHA","A")
    ]
    assert result["commercial_use_permitted"] is False


def test_aramon_historical_report_refuses_partial_sector_table():
    text = REPORT.replace("20-40 20-40 20-40 20-40", "20-40 20-40")
    result = parse_aramon_report_text(text)
    assert result["status"] == "REVIEW_REQUIRED"
    assert result["sectors"] == []


def test_aramon_historical_report_endpoint_exposes_rights_and_provenance(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main

    async def fake_report():
        return {"source_id": "ARAMON_PUBLIC_SNOW_REPORT_ARCHIVE", "status": "PARSED",
                "license_status": "PUBLIC_ACCESS_CONFIRMED_REUSE_RIGHTS_NOT_ESTABLISHED",
                "commercial_use_permitted": False, "sectors": []}

    monkeypatch.setattr(main, "fetch_aramon_public_historical_report", fake_report)
    response = TestClient(main.app).get("/api/v1/observations/aramon/public-history/2015-12-26")
    assert response.status_code == 200
    assert response.json()["commercial_use_permitted"] is False
