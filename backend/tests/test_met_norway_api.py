import os
from pathlib import Path

os.environ.setdefault("FRONTEND_DIR", str(Path(__file__).resolve().parents[2] / "frontend"))

from fastapi.testclient import TestClient

import app.main as main_module

client = TestClient(main_module.app)


def test_met_norway_context_endpoint_is_resort_specific_and_read_only_in_commercial_mode(monkeypatch):
    monkeypatch.setenv("PILOT_COMMERCIAL_MODE", "true")
    calls = []

    async def fake_forecast(resort):
        calls.append(resort)
        return {
            "status": "AVAILABLE",
            "resort": resort,
            "rows": [{"time": "2026-12-22T00:00:00+00:00", "precipitation_mm": 3.0,
                      "precipitation_period_hours": 6}],
            "metadata": {
                "source_id": "MET_NORWAY_LOCATIONFORECAST_2_0",
                "attribution": "Data from MET Norway (CC BY 4.0)",
                "model_engine_input": False,
            },
        }

    monkeypatch.setattr(main_module, "fetch_met_norway_forecast", fake_forecast)
    response = client.get("/api/v1/weather/met-norway?resort=panticosa")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "AVAILABLE"
    assert payload["resort"] == "panticosa"
    assert payload["metadata"]["model_engine_input"] is False
    assert payload["rows"][0]["precipitation_period_hours"] == 6
    assert calls == ["panticosa"]


def test_met_norway_context_rejects_unknown_resort():
    response = client.get("/api/v1/weather/met-norway?resort=cerler")
    assert response.status_code == 422


def test_sources_discloses_met_norway_commercial_terms_and_role():
    response = client.get("/api/sources")
    assert response.status_code == 200
    source = response.json()["met_norway_locationforecast"]
    assert source["status"] == "implemented_on_demand_cached_single_worker"
    assert source["commercial_use_permitted"] is True
    assert source["minimum_cache_seconds"] == 10800
    assert source["cache_scope"] == "process_local_single_worker"
    assert source["outside_nordic_update_interval_hours"] == 6
    assert source["model_engine_input"] is False
    assert source["coverage"] == ["formigal", "panticosa"]
