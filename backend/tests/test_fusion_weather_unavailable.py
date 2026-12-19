from fastapi import HTTPException
from fastapi.testclient import TestClient

import app.main as main_module
import app.aemet_open_data as aemet_module


def test_fusion_returns_partial_unavailable_when_commercial_weather_provider_is_absent(monkeypatch):
    monkeypatch.setenv("PILOT_COMMERCIAL_MODE", "true")
    monkeypatch.setenv("ENABLE_GEOPROCESSING_API", "false")

    async def unavailable_weather(*args, **kwargs):
        raise HTTPException(status_code=503, detail="weather provider unavailable")

    async def snow_report():
        return {"status": "AVAILABLE", "freshness": "fresh", "observations": {}}

    async def aemet_inventory():
        return {"status": "AVAILABLE", "stations": []}

    monkeypatch.setattr(main_module, "_weather_for_request", unavailable_weather)
    monkeypatch.setattr(main_module, "_snow_report_safe", snow_report)
    monkeypatch.setattr(aemet_module, "fetch_aemet_station_inventory", aemet_inventory)

    response = TestClient(main_module.app).get("/api/prediction/fusion?resort=formigal")

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["status"] == "PARTIAL"
    assert payload["prediction_status"] == "UNAVAILABLE"
    assert payload["prediction"] is None
    assert payload["prediction_inputs_current_engine"] == []
    weather = next(item for item in payload["evidence_layers"] if item["source_id"] == "NUMERICAL_WEATHER_FORECAST")
    assert weather["status"] == "UNAVAILABLE"
    assert weather["http_status"] == 503


def test_fusion_does_not_run_simulation_or_persist_when_weather_provider_raises(monkeypatch):
    monkeypatch.setenv("PILOT_COMMERCIAL_MODE", "true")
    monkeypatch.setenv("ENABLE_GEOPROCESSING_API", "false")

    async def unavailable_weather(*args, **kwargs):
        raise RuntimeError("provider unavailable")

    async def snow_report():
        return {"status": "AVAILABLE", "freshness": "fresh", "observations": {}}

    async def aemet_inventory():
        return {"status": "AVAILABLE", "stations": []}

    def forbidden(*args, **kwargs):
        raise AssertionError("simulation or persistence must not run without weather forcing")

    monkeypatch.setattr(main_module, "_weather_for_request", unavailable_weather)
    monkeypatch.setattr(main_module, "_snow_report_safe", snow_report)
    monkeypatch.setattr(main_module, "fetch_aemet_station_inventory", aemet_inventory, raising=False)
    monkeypatch.setattr(main_module, "_result", forbidden)
    monkeypatch.setattr(main_module, "persist_predictions", forbidden)

    response = TestClient(main_module.app).get("/api/prediction/fusion?resort=panticosa")

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["prediction_status"] == "UNAVAILABLE"
    assert payload["prediction"] is None
    assert payload["prediction_inputs_current_engine"] == []
