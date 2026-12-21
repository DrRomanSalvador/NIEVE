import os
from pathlib import Path

os.environ.setdefault("FRONTEND_DIR", str(Path(__file__).resolve().parents[2] / "frontend"))

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_catalog_api_exposes_provenance_without_claiming_verified_elevations():
    response = client.get("/api/pistes?resort=formigal")
    assert response.status_code == 200
    rows = response.json()
    assert len(rows) == 101
    assert all(row["name_source"].startswith("Aramon public") for row in rows)
    assert all(row["difficulty_source"].startswith("Aramon public") for row in rows)
    assert all(row["elevation_status"] == "unverified_proxy" for row in rows)
    assert all(row["cota_max_m"] is None and row["cota_min_m"] is None for row in rows)
    assert all(row["length_m"] is None for row in rows)
    assert all(row["legacy_model_altitude_proxy_status"] == "unverified_internal_proxy_not_for_display" for row in rows)
    assert all(row["geometry_status"] == "unverified_proxy" for row in rows)
    assert all(row["geometry_geojson"] is None for row in rows)


def test_geospatial_api_is_not_mounted_in_shadow_mvp():
    response = client.get("/api/geospatial/pistes")
    assert response.status_code == 404


def test_phase5_ingestion_scheduler_is_disabled_by_default():
    response = client.get("/api/ingestion/status")
    assert response.status_code == 200
    assert response.json()["scheduler_enabled"] is False


def test_metadata_endpoint_states_current_integration_boundaries():
    response = client.get("/api/metadata")
    assert response.status_code == 200
    metadata = response.json()
    assert metadata["catalog_count"] == 147
    assert metadata["catalog_count_by_resort"] == {"formigal": 101, "panticosa": 46}
    assert metadata["scope"] == ["formigal", "panticosa"]
    assert metadata["forecast_mode"] == "demo"
    assert metadata["ingestion_scheduler_enabled"] is False
    assert metadata["geoprocessing_api_enabled"] is False
    assert metadata["persistence_auto_init_enabled"] is False
    assert metadata["operational_status"] == "official_aemet_meteoalerta_feed_endpoint_configured; aramon_live_piste_status_not_ingested"
    assert metadata["ingestion"] == "aemet_hourly_station_observations_and_regional_daily_mountain_forecast; no Open-Meteo Free or Customer API in commercial mode"


from types import SimpleNamespace

import pytest

from app.main import ALERT_HORIZONS, _build_alert_contract


def _alert_fixture(ros_probability=0.30, severe_fraction=0.30, continuity=0.35):
    values = {
        "ros_risk_probability": ros_probability,
        "ros_severe_member_fraction": severe_fraction,
        "ros_severe_member_count": 150,
        "ros_event_threshold_mm": {"p10": 5.0, "p50": 6.0, "p90": 7.0},
        "ros_severe_threshold_mm": {"p10": 20.0, "p50": 22.0, "p90": 24.0},
        "ros_rain_on_snow_mm": {"p10": 5.0, "p50": 8.0, "p90": 12.0},
        "ros_source_rain_on_snow_mm": {"p10": 2.0, "p50": 4.0, "p90": 6.0},
        "physical_continuity_probability": continuity,
        "physical_depth_threshold_probability": 0.90,
        "physical_swe_threshold_probability": 0.92,
        "physical_ros_severe_exclusion_probability": 0.70,
        "physical_continuity_counts": {
            "depth_pass": 450, "swe_pass": 460, "ros_severe_excluded": 350,
            "joint_pass": 175, "ensemble_members": 500,
        },
    }
    return {
        "piste_id": "piste-1",
        "horizons": {horizon: dict(values) for horizon in ALERT_HORIZONS},
    }


def _alert_projection(result, weather=None, snow_report=None, snow_observation=None):
    piste = SimpleNamespace(id="piste-1", name="Test piste", sector="Test sector")
    return _build_alert_contract(
        [piste], [result],
        weather if weather is not None else {"synthetic": False, "stale": False, "provenance_status": "valid"},
        snow_report if snow_report is not None else {"stale": False, "freshness": "fresh"},
        {"piste-1": snow_observation if snow_observation is not None else {
            "observed_at": "2026-12-13T10:00:00Z",
            "spatial_scope": "individual_piste", "piste_id": "piste-1",
        }},
    )


@pytest.mark.parametrize(
    "fraction,expected",
    [(0.299999, "low"), (0.30, "moderate"), (0.599999, "moderate"), (0.60, "high")],
)
def test_p3_ros_severity_uses_severe_member_fraction_boundaries(fraction, expected):
    result = _alert_fixture(severe_fraction=fraction)
    items, _ = _alert_projection(result)
    ros = next(item for item in items if item["type"] == "ROS_RISK")
    assert ros["value"] == ros["ros_event_probability"] == 0.30
    assert ros["severity"] == expected
    assert ros["severity_basis"] == "ros_severe_member_fraction"
    assert ros["ros_severe_member_count"] == 150
    assert ros["ros_event_threshold_mm"]["p50"] == 6.0
    assert ros["ros_severe_threshold_mm"]["p50"] == 22.0
    assert ros["ros_rain_on_snow_mm"]["p50"] == 8.0
    assert ros["ros_source_rain_on_snow_mm"]["p50"] == 4.0


def test_p3_ros_emission_boundary_is_inclusive_at_point_three():
    items_at, _ = _alert_projection(_alert_fixture(ros_probability=0.30))
    items_below, _ = _alert_projection(_alert_fixture(ros_probability=0.299999))
    assert any(item["type"] == "ROS_RISK" for item in items_at)
    assert not any(item["type"] == "ROS_RISK" for item in items_below)


@pytest.mark.parametrize(
    "continuity,expected",
    [(0.35, "moderate"), (0.150001, "moderate"), (0.15, "high")],
)
def test_p3_continuity_severity_uses_failure_probability_boundaries(continuity, expected):
    result = _alert_fixture(continuity=continuity)
    items, _ = _alert_projection(result)
    item = next(item for item in items if item["type"] == "LOW_PHYSICAL_CONTINUITY")
    assert item["value"] == item["physical_continuity_probability"] == continuity
    assert item["physical_continuity_failure_probability"] == pytest.approx(1.0 - continuity)
    assert item["severity"] == expected
    assert item["severity_basis"] == "physical_continuity_failure_probability"
    assert item["physical_depth_threshold_probability"] == 0.90
    assert item["physical_swe_threshold_probability"] == 0.92
    assert item["physical_ros_severe_exclusion_probability"] == 0.70
    assert item["physical_continuity_counts"]["ensemble_members"] == 500


@pytest.mark.parametrize("bad_value", [None, float("nan"), float("inf"), -float("inf")])
def test_p3_missing_or_nonfinite_primary_probability_is_unavailable_not_zero(bad_value):
    result = _alert_fixture(ros_probability=bad_value, continuity=bad_value)
    items, evaluations = _alert_projection(result)
    assert items == []
    assert all(item["status"] == "unavailable" for item in evaluations)
    assert all("value" not in item for item in evaluations)


def test_p3_missing_ros_severe_fraction_does_not_invent_severity():
    result = _alert_fixture(severe_fraction=None)
    items, _ = _alert_projection(result)
    ros = next(item for item in items if item["type"] == "ROS_RISK")
    assert ros["value"] == 0.30
    assert ros["severity"] is None
    assert ros["status"] == "unavailable"


def test_p3_missing_p2_marginals_are_null_and_alert_is_degraded():
    result = _alert_fixture()
    result["horizons"]["24h"]["physical_depth_threshold_probability"] = None
    items, evaluations = _alert_projection(result)
    item = next(item for item in items if item["type"] == "LOW_PHYSICAL_CONTINUITY" and item["horizon"] == "24h")
    assert item["physical_depth_threshold_probability"] is None
    assert item["status"] == "degraded"
    evaluation = next(item for item in evaluations if item["type"] == "LOW_PHYSICAL_CONTINUITY" and item["horizon"] == "24h")
    assert evaluation["status"] == "degraded"


@pytest.mark.parametrize(
    "weather,snow_report,snow_observation",
    [
        ({"synthetic": True, "stale": False}, {"stale": False}, {"observed_at": "x"}),
        ({"synthetic": False, "stale": True}, {"stale": False}, {"observed_at": "x"}),
        ({"synthetic": False, "stale": False}, {"stale": True}, {"observed_at": "x"}),
        ({"synthetic": False, "stale": False}, {"stale": False}, None),
    ],
)
def test_p3_synthetic_or_stale_inputs_are_degraded(weather, snow_report, snow_observation):
    result = _alert_fixture()
    observations = {"piste-1": snow_observation} if snow_observation is not None else {}
    piste = SimpleNamespace(id="piste-1", name="Test piste", sector="Test sector")
    items, _ = _build_alert_contract([piste], [result], weather, snow_report, observations)
    assert items
    assert all(item["status"] == "degraded" for item in items)


def test_p3_alerts_are_unique_and_sorted_by_piste_horizon_and_type():
    result = _alert_fixture()
    items, evaluations = _alert_projection(result)
    keys = [(x["piste_id"], x["horizon"], x["type"]) for x in items]
    assert len(keys) == len(set(keys))
    assert [x["horizon"] for x in items[::2]] == list(ALERT_HORIZONS)
    assert [x["type"] for x in items[:2]] == ["LOW_PHYSICAL_CONTINUITY", "ROS_RISK"]
    assert len(evaluations) == 10


def test_p3_duplicate_logical_alert_key_raises_integrity_error():
    result = _alert_fixture()
    piste = SimpleNamespace(id="piste-1", name="Test piste", sector="Test sector")
    with pytest.raises(ValueError, match="duplicate logical alert key"):
        _build_alert_contract(
            [piste, piste], [result, result],
            {"synthetic": False, "stale": False},
            {"stale": False, "freshness": "fresh"},
            {"piste-1": {"observed_at": "2026-12-13T10:00:00Z"}},
        )


def test_p3_prediction_and_alert_projection_share_identical_contract():
    result = _alert_fixture()
    first_items, first_evaluations = _alert_projection(result)
    second_items, second_evaluations = _alert_projection(result)
    assert first_items == second_items
    assert first_evaluations == second_evaluations


@pytest.mark.parametrize("invalid", [-0.01, 1.01])
def test_p3_out_of_range_probabilities_are_unavailable_not_clipped(invalid):
    result = _alert_fixture(ros_probability=invalid, continuity=invalid)
    items, evaluations = _alert_projection(result)
    assert items == []
    assert all(item["status"] == "unavailable" for item in evaluations)


def test_p3_low_continuity_severity_band_is_unreachable_after_emission_gate():
    result = _alert_fixture(continuity=0.350001)
    items, _ = _alert_projection(result)
    assert not any(item["type"] == "LOW_PHYSICAL_CONTINUITY" for item in items)


def test_p3_predictions_and_alerts_endpoints_share_projection_for_same_snapshot(monkeypatch):
    import app.main as main_module

    snapshot = {"snapshot_id": "p3-test-snapshot", "synthetic": False, "stale": False}
    async def fake_weather(resort, mode):
        return {"data": [], "metadata": dict(snapshot)}
    async def fake_snow():
        return {"stale": False, "freshness": "fresh", "status": "ok"}
    result_inputs = []
    async def fake_result(piste, weather, snow_observation=None):
        result_inputs.append(snow_observation)
        result = _alert_fixture()
        result["piste_id"] = piste.id
        return result
    async def fake_persist(*args, **kwargs):
        return None

    monkeypatch.setattr(main_module, "_weather", fake_weather)
    monkeypatch.setattr(main_module, "_snow_report_safe", fake_snow)
    monkeypatch.setattr(main_module, "_result", fake_result)
    monkeypatch.setattr(main_module, "sector_observation", lambda *args: {"observed_at": "2026-12-13T10:00:00Z"})
    monkeypatch.setattr(main_module, "build_normalized_observations", lambda *args: [])
    monkeypatch.setattr(main_module, "persist_predictions", fake_persist)

    predictions = client.get("/api/predictions?resort=formigal&mode=demo")
    alerts = client.get("/api/alerts?resort=formigal&mode=demo")
    assert predictions.status_code == alerts.status_code == 200
    prediction_payload, alert_payload = predictions.json(), alerts.json()
    assert prediction_payload["weather_snapshot_id"] == alert_payload["weather_snapshot_id"] == "p3-test-snapshot"
    assert prediction_payload["model_version"] == alert_payload["model_version"]
    assert prediction_payload["alert_items"] == alert_payload["items"]
    assert result_inputs and all(value is None for value in result_inputs)


def test_p3_missing_source_provenance_marks_computed_alerts_degraded():
    items, _ = _alert_projection(
        _alert_fixture(), weather={}, snow_report={}, snow_observation={"observed_at": "x"}
    )
    assert items
    assert all(item["status"] == "degraded" for item in items)


@pytest.mark.parametrize(
    "status,expected,reasons",
    [
        ("valid", "valid", []),
        ("degraded", "degraded", ["weather_provenance_degraded"]),
        ("unavailable", "unavailable", ["weather_provenance_unavailable"]),
        ("unknown", "degraded", ["weather_provenance_status_missing_or_invalid"]),
        (None, "degraded", ["weather_provenance_status_missing_or_invalid"]),
    ],
)
def test_weather_provenance_status_is_propagated_to_alert_quality(status, expected, reasons):
    from app.main import _alert_input_quality
    metadata = {"synthetic": False, "stale": False}
    if status is not None:
        metadata["provenance_status"] = status
    quality, actual_reasons = _alert_input_quality(
        metadata,
        {"stale": False, "freshness": "fresh"},
        {"observed_at": "2026-12-13T10:00:00Z",
         "spatial_scope": "individual_piste", "piste_id": "piste-1"},
        piste_id="piste-1",
    )
    assert quality == expected
    assert all(reason in actual_reasons for reason in reasons)


def test_valid_provenance_with_contradictory_synthetic_flag_is_degraded():
    from app.main import _alert_input_quality
    quality, reasons = _alert_input_quality(
        {"provenance_status": "valid", "synthetic": True, "stale": False},
        {"stale": False, "freshness": "fresh"},
        {"observed_at": "2026-12-13T10:00:00Z",
         "spatial_scope": "individual_piste", "piste_id": "piste-1"},
        piste_id="piste-1",
    )
    assert quality == "degraded"
    assert "synthetic_weather_forecast" in reasons


def test_unavailable_weather_provenance_makes_alert_evaluations_unavailable():
    items, evaluations = _alert_projection(
        _alert_fixture(),
        weather={"provenance_status": "unavailable", "synthetic": False, "stale": False},
        snow_report={"stale": False, "freshness": "fresh"},
        snow_observation={"observed_at": "2026-12-13T10:00:00Z"},
    )
    assert items
    assert all(item["status"] == "unavailable" for item in items)
    assert all(item["status"] == "unavailable" for item in evaluations)


def test_open_meteo_source_metadata_discloses_fail_closed_commercial_mode(monkeypatch):
    monkeypatch.delenv("OPEN_METEO_API_KEY", raising=False)
    response = client.get("/api/sources")
    assert response.status_code == 200
    source = response.json()["open_meteo"]
    assert source["status"] == "implemented_fail_closed"
    assert source["runtime_mode"] == "demo"
    assert source["commercial_credentials_configured"] is False
    assert source["synthetic_fallback_in_commercial_mode"] is False
    assert "http_503_no_synthetic_fallback" in source["resilience"]


def test_sector_depth_report_cannot_be_treated_as_piste_level_alert_input():
    from app.main import _alert_input_quality
    quality, reasons = _alert_input_quality(
        {"provenance_status": "valid", "synthetic": False, "stale": False},
        {"stale": False, "freshness": "fresh"},
        {
            "observed_at": "2026-12-21T10:00:00Z",
            "spatial_scope": "sector_report_not_individual_piste",
            "resort": "formigal", "sector": "Anayet",
        },
        piste_id="for-001",
    )
    assert quality == "degraded"
    assert "snow_observation_not_piste_specific" in reasons


def test_piste_prediction_keeps_sector_report_as_context_not_initial_condition(monkeypatch):
    import app.main as main_module

    sector_record = {
        "resort": "formigal", "sector": "Anayet",
        "depth_min_cm": 30, "depth_max_cm": 50,
        "observed_at": "2026-12-21T10:00:00Z",
        "spatial_scope": "sector_report_not_individual_piste",
    }
    calls = []

    async def fake_weather(*args, **kwargs):
        return {"data": [], "metadata": {
            "source": "open_meteo_public", "snapshot_id": "test-snapshot",
            "snapshot_sha256": "a" * 64, "synthetic": False, "stale": False,
            "provenance_status": "valid",
        }}

    async def fake_snow():
        return {"status": "fresh_sector_depth_observations", "freshness": "fresh",
                "stale": False, "observations": {"anayet": sector_record}}

    async def fake_result(piste, weather, snow_observation=None):
        calls.append(snow_observation)
        return {"piste_id": piste.id, "initial_swe_status": "synthetic_unobserved_prior",
                "horizons": {}}

    async def fake_geo(piste_ids):
        return {}

    async def fake_source(resort):
        return {"status": "AVAILABLE"}

    async def fake_persist(*args, **kwargs):
        return None

    monkeypatch.setattr(main_module, "_weather_for_request", fake_weather)
    monkeypatch.setattr(main_module, "_snow_report_safe", fake_snow)
    monkeypatch.setattr(main_module, "sector_observation", lambda *args: dict(sector_record))
    monkeypatch.setattr(main_module, "_result", fake_result)
    monkeypatch.setattr(main_module, "get_piste_geospatial", fake_geo)
    monkeypatch.setattr(main_module, "load_source_evidence", fake_source)
    monkeypatch.setattr(main_module, "build_normalized_observations", lambda *args: [])
    monkeypatch.setattr(main_module, "persist_predictions", fake_persist)

    response = client.get("/api/predictions/for-001?mode=demo")
    assert response.status_code == 200, response.text
    payload = response.json()
    assert calls == [None]
    assert payload["snow_observation"]["spatial_scope"] == "sector_report_not_individual_piste"
    assert payload["snow_observation_use"]["used_as_piste_initial_condition"] is False
    assert payload["snow_observation_use"]["status"] == "CONTEXT_ONLY_NOT_USED_AS_PISTE_INITIAL_CONDITION"
    assert payload["snow_initial_state"]["synthetic"] is True
    assert payload["snow_initial_state"]["source"] == "synthetic_model_prior"
    assert payload["initial_state"]["kind"] == "synthetic"


def test_commercial_fusion_abstains_when_only_sector_snow_depth_is_available(monkeypatch):
    import app.main as main_module
    import app.aemet_open_data as aemet_open_data_module

    monkeypatch.setenv("PILOT_COMMERCIAL_MODE", "true")
    monkeypatch.setenv("ENABLE_GEOPROCESSING_API", "false")

    async def available(*args, **kwargs):
        return {"status": "AVAILABLE", "observations": []}

    async def source_available(*args, **kwargs):
        return {"status": "AVAILABLE", "source_id": "fixture"}

    async def fake_weather(*args, **kwargs):
        return {"data": [], "metadata": {
            "source": "ecmwf_aifs_single", "synthetic": False, "stale": False,
            "provenance_status": "valid", "snapshot_sha256": "a" * 64,
        }}

    async def fake_snow():
        return {
            "status": "fresh_sector_depth_observations",
            "freshness": "fresh", "stale": False,
            "observations": {
                "anayet": {
                    "resort": "formigal", "sector": "Anayet",
                    "depth_min_cm": 30, "depth_max_cm": 50,
                    "spatial_scope": "sector_report_not_individual_piste",
                    "observed_at": "2026-12-21T10:00:00Z",
                }
            },
        }

    async def prediction_must_not_run(*args, **kwargs):
        raise AssertionError("commercial fusion must abstain without piste-specific snow observations")

    monkeypatch.setattr(main_module, "fetch_aemet_station_observations", available)
    monkeypatch.setattr(aemet_open_data_module, "fetch_aemet_station_inventory", available)
    monkeypatch.setattr(main_module, "_fusion_saih_context", source_available)
    monkeypatch.setattr(main_module, "_fusion_erhin_context", source_available)
    monkeypatch.setattr(main_module, "_fusion_dem_for_resort", source_available)
    monkeypatch.setattr(main_module, "_fusion_sentinel2_for_resort", source_available)
    monkeypatch.setattr(main_module, "load_source_evidence", source_available)
    monkeypatch.setattr(main_module, "_weather_for_request", fake_weather)
    monkeypatch.setattr(main_module, "_snow_report_safe", fake_snow)
    monkeypatch.setattr(main_module, "_result", prediction_must_not_run)

    response = client.get("/api/prediction/fusion?resort=formigal")
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["prediction_status"] == "UNAVAILABLE"
    assert payload["prediction"] is None
    assert "piste-specific" in payload["prediction_reason"]
