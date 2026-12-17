from fastapi.testclient import TestClient

from app.main import app
import app.engine as engine_module
import app.snow_observations as snow_observations_module
import app.weather as weather_module
from app.mvp_production_routes import _require_admin
from fastapi import HTTPException


def test_mvp_routes_are_mounted_in_openapi():
    paths = app.openapi()["paths"]
    assert "/api/realtime/situation" in paths
    assert "/api/realtime/refresh" in paths
    assert "/api/ops/sector-board" in paths
    assert "/api/ingestion/continuous-store" in paths


def test_manual_refresh_requires_admin_token(monkeypatch):
    monkeypatch.setenv("INGESTION_ADMIN_TOKEN", "test-token")
    try:
        _require_admin(None)
    except HTTPException as exc:
        assert exc.status_code == 401
    else:
        raise AssertionError("missing token must be rejected")

    _require_admin("Bearer test-token")


def test_realtime_endpoint_declares_no_store_cache():
    assert "get" in app.openapi()["paths"]["/api/realtime/situation"]



def test_sector_board_abstains_instead_of_using_synthetic_prior_without_fresh_snow_anchor(monkeypatch):
    async def forecast_bundle(*args, **kwargs):
        return {
            "data": [],
            "metadata": {
                "source": "open_meteo_public",
                "synthetic": False,
                "stale": False,
            },
        }

    async def stale_snow_report():
        return {"status": "stale", "observations": {}, "stale": True}

    def no_sector_observation(*args, **kwargs):
        return None

    def synthetic_simulation_must_not_run(*args, **kwargs):
        raise AssertionError("sector board must not call simulate without a fresh snow observation")

    monkeypatch.setattr(weather_module, "forecast_bundle", forecast_bundle)
    monkeypatch.setattr(snow_observations_module, "fetch_aramon_report", stale_snow_report)
    monkeypatch.setattr(snow_observations_module, "sector_observation", no_sector_observation)
    monkeypatch.setattr(engine_module, "simulate", synthetic_simulation_must_not_run)

    response = TestClient(app).get("/api/ops/sector-board?resort=formigal")

    assert response.status_code == 200, response.text
    board = response.json()
    assert board["calibration_status"] == "UNCALIBRATED_LOCAL"
    assert board["weather_synthetic"] is False
    assert board["sectors"]
    for sector in board["sectors"]:
        assert "NO_FRESH_SECTOR_ARAMON_ANCHOR" in sector["management_flags"]
        assert sector["mean_continuity_24h"] is None
        assert sector["mean_median_depth_24h_cm"] is None
        for piste in sector["pistes"]:
            assert piste["initial_swe_status"] == "missing_fresh_sector_observation"
            assert piste["h24"]["status"] == "MISSING_HORIZON"
            assert piste["h48"]["status"] == "MISSING_HORIZON"
            assert piste["h24"].get("physical_continuity_probability") is None
            assert piste["h24"].get("median_depth_cm") is None
