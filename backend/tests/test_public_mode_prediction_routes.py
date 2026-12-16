import asyncio

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import main


def test_public_weather_mode_persists_real_provider_bundle(monkeypatch):
    async def forecast_bundle(lat, lon, mode):
        assert mode == "public"
        return {
            "data": [{"temperature_c": -2.0}],
            "metadata": {
                "source": "open_meteo_public",
                "synthetic": False,
                "stale": False,
                "snapshot_id": "a" * 24,
            },
        }

    async def persist_weather_snapshot(bundle):
        return {"persisted": True, "backend": "postgresql"}

    monkeypatch.setattr(main, "forecast_bundle", forecast_bundle)
    monkeypatch.setattr(main, "persist_weather_snapshot", persist_weather_snapshot)

    result = asyncio.run(main._weather_uncached("formigal", "public"))

    assert result["metadata"]["source"] == "open_meteo_public"
    assert result["metadata"]["synthetic"] is False
    assert result["metadata"]["backend"] == "postgresql"


def test_public_weather_mode_fails_closed_without_provider(monkeypatch):
    async def unavailable(*args, **kwargs):
        raise RuntimeError("provider unavailable")

    monkeypatch.setattr(main, "forecast_bundle", unavailable)

    with pytest.raises(HTTPException) as exc:
        asyncio.run(main._weather_uncached("formigal", "public"))

    assert exc.value.status_code == 503
    assert "synthetic fallback is disabled" in exc.value.detail


def test_prediction_route_accepts_public_mode_and_labels_provider(monkeypatch):
    async def weather_for_request(resort, mode, cycle_id=None):
        assert resort == "formigal"
        assert mode == "public"
        return {
            "data": [{"temperature_c": -2.0}],
            "metadata": {
                "source": "open_meteo_public",
                "synthetic": False,
                "snapshot_id": "b" * 24,
            },
        }

    async def snow_report():
        return {"status": "source_unavailable", "observations": {}, "stale": True}

    async def result(*args, **kwargs):
        return {"horizons": {}}

    async def persist(*args, **kwargs):
        return None

    async def geospatial(*args, **kwargs):
        return {}

    monkeypatch.setattr(main, "_weather_for_request", weather_for_request)
    monkeypatch.setattr(main, "_snow_report_safe", snow_report)
    monkeypatch.setattr(main, "_result", result)
    monkeypatch.setattr(main, "persist_predictions", persist)
    monkeypatch.setattr(main, "get_piste_geospatial", geospatial)
    monkeypatch.setattr(main, "build_normalized_observations", lambda *args: [])
    monkeypatch.setattr(main, "_build_explanatory_factors", lambda *args: {})

    monkeypatch.setenv("INGESTION_SCHEDULER_ENABLED", "false")
    response = TestClient(main.app).get("/api/predictions/for-001?mode=public")

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["mode"] == "public"
    assert payload["forecast_provider"] == "Open-Meteo public API"
    assert payload["weather_provenance"]["source"] == "open_meteo_public"



def test_all_mvp_routes_are_registered_in_main_openapi():
    paths = main.app.openapi()["paths"]
    expected = {
        "/api/realtime/situation",
        "/api/realtime/refresh",
        "/api/ops/sector-board",
        "/api/ingestion/continuous-store",
        "/api/ingestion/status",
        "/api/ingestion/run",
        "/api/predictions/{piste_id}",
        "/api/predictions",
        "/api/alerts",
    }
    assert expected.issubset(paths.keys())
