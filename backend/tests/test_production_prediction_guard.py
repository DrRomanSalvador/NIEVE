import asyncio

from fastapi.testclient import TestClient

import app.main as main_module
from app.catalog import PISTES


def test_missing_snow_observation_result_has_complete_null_horizon_schema():
    result = main_module._missing_snow_observation_result(PISTES[0])

    assert result["initial_swe_status"] == "missing_fresh_sector_observation"
    assert result["initial_snow_depth_cm"] == {"p10": None, "p50": None, "p90": None}
    assert result["initial_snow_observation"] is None
    assert set(result["horizons"]) == set(main_module.HORIZONS)
    for horizon in result["horizons"].values():
        assert horizon["swe_mm"] == {"p10": None, "p50": None, "p90": None}
        assert horizon["snow_depth_cm"] == {"p10": None, "p50": None, "p90": None}
        assert horizon["physical_continuity_probability"] is None
        assert horizon["ros_risk_probability"] is None
        assert horizon["uncertainty"] == "not_evaluable"
        assert horizon["confidence"] == "not_evaluable"


def test_railway_production_abstains_before_calling_the_synthetic_engine(monkeypatch):
    monkeypatch.setenv("RAILWAY_ENVIRONMENT_NAME", "production")

    def forbidden(*args, **kwargs):
        raise AssertionError("production must not call the engine without a fresh snow observation")

    monkeypatch.setattr(main_module, "_simulate_cached", forbidden)
    result = asyncio.run(main_module._result(PISTES[0], [], None))

    assert result["initial_swe_status"] == "missing_fresh_sector_observation"
    assert all(
        horizon["swe_mm"] == {"p10": None, "p50": None, "p90": None}
        and horizon["physical_continuity_probability"] is None
        and horizon["ros_risk_probability"] is None
        for horizon in result["horizons"].values()
    )


def _install_production_route_stubs(monkeypatch, persisted):
    async def weather_for_request(resort, mode, cycle_id=None):
        return {
            "data": [],
            "metadata": {
                "source": "open_meteo_public",
                "data_type": "forecast",
                "fetched_at": "2026-12-17T11:00:00+00:00",
                "is_live": True,
                "stale": False,
                "synthetic": False,
                "served_from_cache": False,
                "snapshot_id": "a" * 24,
                "snapshot_sha256": "a" * 64,
                "provenance_status": "valid",
                "coordinates": {"latitude": 42.77, "longitude": -0.36},
                "hourly_summary": {"hour_count": 336},
            },
        }

    async def snow_report_safe():
        return {
            "status": "stale",
            "source": "aramon_public_daily_snow_report",
            "report_issued_at": None,
            "fetched_at": "2026-12-17T11:00:00+00:00",
            "freshness": "stale",
            "is_live": False,
            "stale": True,
            "served_from_cache": False,
            "observations": {},
        }

    def no_sector_observation(*args, **kwargs):
        return None

    async def persist_predictions(entries, mode, observations):
        persisted.extend(entries)
        return True

    async def get_piste_geospatial(piste_ids=None):
        return {}

    async def no_op():
        return None

    monkeypatch.setenv("RAILWAY_ENVIRONMENT_NAME", "production")
    monkeypatch.setattr(main_module, "_weather_for_request", weather_for_request)
    monkeypatch.setattr(main_module, "_snow_report_safe", snow_report_safe)
    monkeypatch.setattr(main_module, "sector_observation", no_sector_observation)
    monkeypatch.setattr(main_module, "persist_predictions", persist_predictions)
    monkeypatch.setattr(main_module, "build_normalized_observations", lambda *args: [])
    monkeypatch.setattr(main_module, "get_piste_geospatial", get_piste_geospatial)
    monkeypatch.setattr(main_module, "_build_explanatory_factors", lambda *args: {})
    monkeypatch.setattr(main_module, "start_scheduler", no_op)
    monkeypatch.setattr(main_module, "stop_scheduler", no_op)
    monkeypatch.setattr(main_module, "start_clms_raster_scheduler", no_op)
    monkeypatch.setattr(main_module, "stop_clms_raster_scheduler", no_op)
    monkeypatch.setattr(
        main_module,
        "_simulate_cached",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            AssertionError("synthetic engine must not run without a fresh snow observation")
        ),
    )


def test_production_piste_prediction_api_returns_missing_not_synthetic(monkeypatch):
    persisted = []
    _install_production_route_stubs(monkeypatch, persisted)

    with TestClient(main_module.app) as client:
        response = client.get("/api/predictions/for-001?mode=public")

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["initial_state"]["kind"] == "missing"
    assert payload["initial_state"]["anchor_source"] is None
    assert payload["snow_initial_state"]["source"] == "missing"
    assert payload["snow_initial_state"]["data_type"] == "missing"
    assert payload["snow_initial_state"]["synthetic"] is False
    result = payload["result"]
    assert result["initial_swe_status"] == "missing_fresh_sector_observation"
    assert result["initial_snow_depth_cm"] == {"p10": None, "p50": None, "p90": None}
    assert result["horizons"]["24h"]["swe_mm"] == {"p10": None, "p50": None, "p90": None}
    assert result["horizons"]["24h"]["physical_continuity_probability"] is None
    assert result["horizons"]["24h"]["ros_risk_probability"] is None
    assert len(persisted) == 1
    assert persisted[0][1]["initial_swe_status"] == "missing_fresh_sector_observation"


def test_production_alerts_are_unavailable_not_synthetic_probabilities(monkeypatch):
    persisted = []
    _install_production_route_stubs(monkeypatch, persisted)

    with TestClient(main_module.app) as client:
        response = client.get("/api/alerts?resort=formigal&mode=public")

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["items"] == []
    assert payload["piste_predictions"]
    assert all(
        horizon["swe_mm"] == {"p10": None, "p50": None, "p90": None}
        and horizon["physical_continuity_probability"] is None
        and horizon["ros_risk_probability"] is None
        for piste in payload["piste_predictions"]
        for horizon in piste["horizons"].values()
    )
    assert payload["evaluations"]
    assert all(item["status"] == "unavailable" for item in payload["evaluations"])
