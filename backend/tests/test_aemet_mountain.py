from datetime import datetime, timezone

from app.aemet_mountain import parse_aemet_mountain_bulletin


def test_aemet_bulletin_extracts_only_explicit_named_station_snow_depths():
    html = """
    <html><body>
      <p>En las 24 horas previas a las 09:00 hora oficial del 14 de diciembre de 2026</p>
      <p>Espesor de nieve acumulado de 14 cm en Formigal Sarrios (1800 m),
      y 1 cm en Panticosa Petrosos (1850 m).</p>
      <script>99 cm en Formigal Sarrios (1800 m)</script>
    </body></html>
    """
    result = parse_aemet_mountain_bulletin(
        html, fetched_at=datetime(2026, 12, 14, 10, tzinfo=timezone.utc)
    )
    assert result["status"] == "AVAILABLE"
    assert len(result["observations"]) == 2
    assert result["observations"][0]["value_cm"] == 14.0
    assert result["observations"][0]["variable"] == "snowfall"
    assert result["observations"][0]["accumulation_period_hours"] == 24
    assert result["observations"][0]["value_semantics"] == "SNOWFALL_ACCUMULATED_OVER_PREVIOUS_24_HOURS"
    assert result["observations"][0]["resort"] == "formigal"
    assert result["observations"][1]["value_cm"] == 1.0
    assert result["observations"][1]["resort"] == "panticosa"
    assert all(x["measurement_support"] == "AEMET_NAMED_STATION" for x in result["observations"])


def test_aemet_bulletin_missing_station_values_remain_unavailable_not_zero():
    html = """
    <p>En las 24 horas previas a las 09:00 hora oficial del 14 de diciembre de 2026</p>
    <p>Espesor de nieve acumulado de 37 cm en Respomuso (2145 m).</p>
    """
    result = parse_aemet_mountain_bulletin(html)
    assert result["status"] == "NO_USABLE_STATION_OBSERVATIONS"
    assert result["observations"] == []


def test_aemet_bulletin_rejects_mismatched_station_elevation_and_missing_timestamp():
    html = """
    <p>Espesor de nieve acumulado de 14 cm en Formigal Sarrios (1900 m).</p>
    """
    result = parse_aemet_mountain_bulletin(html)
    assert result["status"] == "NO_USABLE_STATION_OBSERVATIONS"
    assert result["observations"] == []


def test_aemet_mountain_endpoint_exposes_public_station_provenance(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main

    async def fake_bulletin():
        return {
            "source": "AEMET_MOUNTAIN_BULLETIN",
            "status": "AVAILABLE",
            "observations": [{
                "station_id": "formigal_sarrios",
                "resort": "formigal",
                "value_cm": 14.0,
                "measurement_support": "AEMET_NAMED_STATION",
            }],
        }

    monkeypatch.setattr(main, "fetch_aemet_mountain_bulletin", fake_bulletin)
    response = TestClient(main.app).get("/api/v1/observations/aemet/mountain")
    assert response.status_code == 200
    assert response.json()["observations"][0]["value_cm"] == 14.0
