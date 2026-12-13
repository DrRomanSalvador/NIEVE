import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.weather import _attach_snapshot
from app.db import validate_weather_snapshot
import app.main as main_module


def _rows():
    start = datetime(2026, 12, 1, tzinfo=timezone.utc)
    rows = []
    for index in range(336):
        rows.append({
            "time": (start + timedelta(hours=index)).isoformat(),
            "temperature_c": -2.0, "precip_mm": 0.1, "rain_mm": 0.0,
            "snowfall_cm": 0.2, "wind_kmh": 8.0, "radiation_wm2": 10.0,
        })
    return rows


def _external_bundle():
    payload = json.dumps({"hourly": {"time": ["source"]}}).encode("utf-8")
    bundle = {
        "data": _rows(),
        "metadata": {
            "source": "open_meteo", "data_type": "forecast",
            "fetched_at": "2026-12-01T00:00:00+00:00",
            "is_live": True, "stale": False, "synthetic": False,
            "served_from_cache": False,
        },
        "raw_payload_bytes": payload,
    }
    return _attach_snapshot(bundle, 42.77, -0.36)


def test_p4_canonical_sha256_remains_the_existing_exact_serialization():
    bundle = _external_bundle()
    coordinates = {"latitude": 42.77, "longitude": -0.36}
    canonical = json.dumps(
        {"coordinates": coordinates, "hourly": bundle["data"]},
        sort_keys=True, separators=(",", ":"), ensure_ascii=False,
    ).encode("utf-8")
    digest = hashlib.sha256(canonical).hexdigest()
    assert bundle["metadata"]["snapshot_sha256"] == digest
    assert bundle["metadata"]["snapshot_id"] == digest[:24]
    assert len(digest) == 64
    assert len(bundle["metadata"]["snapshot_id"]) == 24


def test_p4_snapshot_capture_metadata_is_excluded_from_content_identity():
    first = _external_bundle()
    second = _external_bundle()
    assert first["metadata"]["capture_id"] != second["metadata"]["capture_id"]
    assert first["metadata"]["snapshot_sha256"] == second["metadata"]["snapshot_sha256"]


def test_p4_validation_accepts_exactly_336_ordered_rows_and_original_payload():
    bundle = _external_bundle()
    validated = validate_weather_snapshot(bundle)
    assert len(validated["rows"]) == 336
    assert validated["start_time"] < validated["end_time"]
    assert validated["raw_payload_bytes"] == bundle["raw_payload_bytes"]
    assert validated["source_payload_sha256"] == hashlib.sha256(bundle["raw_payload_bytes"]).hexdigest()


@pytest.mark.parametrize("mutation", ["short", "duplicate_time", "out_of_order", "missing_value"])
def test_p4_validation_rejects_hourly_integrity_failures(mutation):
    bundle = _external_bundle()
    if mutation == "short":
        bundle["data"] = bundle["data"][:-1]
    elif mutation == "duplicate_time":
        bundle["data"][10]["time"] = bundle["data"][9]["time"]
        bundle = _attach_snapshot(
            {"data": bundle["data"], "metadata": bundle["metadata"], "raw_payload_bytes": bundle["raw_payload_bytes"]},
            42.77, -0.36,
        )
    elif mutation == "out_of_order":
        bundle["data"][10], bundle["data"][11] = bundle["data"][11], bundle["data"][10]
        bundle = _attach_snapshot(
            {"data": bundle["data"], "metadata": bundle["metadata"], "raw_payload_bytes": bundle["raw_payload_bytes"]},
            42.77, -0.36,
        )
    else:
        bundle["data"][5]["rain_mm"] = float("nan")
        bundle = _attach_snapshot(
            {"data": bundle["data"], "metadata": bundle["metadata"], "raw_payload_bytes": bundle["raw_payload_bytes"]},
            42.77, -0.36,
        )
    with pytest.raises(ValueError):
        validate_weather_snapshot(bundle)


def test_p4_synthetic_payload_is_not_misrepresented_as_external_source():
    bundle = _attach_snapshot({
        "data": _rows(),
        "metadata": {
            "source": "synthetic_demo", "data_type": "synthetic_estimate",
            "fetched_at": "2026-12-01T00:00:00+00:00", "synthetic": True,
            "stale": False, "served_from_cache": False,
        },
        "raw_payload_bytes": None,
    }, 42.77, -0.36)
    validated = validate_weather_snapshot(bundle)
    assert bundle["metadata"]["provenance_status"] == "degraded"
    assert validated["raw_payload"] is None
    assert validated["raw_payload_bytes"] is None
    assert validated["source_payload_sha256"] is None


def test_p4_external_payload_is_required_and_hashes_original_bytes():
    bundle = _external_bundle()
    bundle["raw_payload_bytes"] = None
    with pytest.raises(ValueError, match="original source payload bytes"):
        validate_weather_snapshot(bundle)


def test_p4_unavailable_provenance_is_a_distinct_supported_state():
    bundle = _external_bundle()
    bundle["metadata"]["provenance_status"] = "unavailable"
    assert validate_weather_snapshot(bundle)["metadata"]["provenance_status"] == "unavailable"


def test_p4_weather_persistence_precedes_simulation_and_endpoints_share_traceability(monkeypatch):
    client = TestClient(main_module.app)
    events = []

    async def fake_forecast(lat, lon, mode):
        return _external_bundle()

    async def fake_snapshot_persist(bundle):
        events.append("persist_snapshot")
        return {
            "snapshot_id": bundle["metadata"]["snapshot_id"],
            "snapshot_sha256": bundle["metadata"]["snapshot_sha256"],
            "capture_id": bundle["metadata"]["capture_id"],
            "fetched_at": bundle["metadata"]["fetched_at"],
            "snapshot_at": bundle["metadata"]["snapshot_at"],
            "ingested_at": "2026-12-01T00:00:01+00:00",
            "provenance_status": bundle["metadata"]["provenance_status"],
            "persistence_status": "persisted",
        }

    async def fake_snow():
        return {"stale": False, "freshness": "fresh", "status": "ok"}

    async def fake_result(piste, weather, snow_observation=None):
        events.append("simulate")
        return {
            "piste_id": piste.id,
            "horizons": {
                horizon: {
                    "ros_risk_probability": 0.0,
                    "ros_severe_member_fraction": 0.0,
                    "ros_severe_member_count": 0,
                    "ros_event_threshold_mm": {"p50": 5.0},
                    "ros_severe_threshold_mm": {"p50": 20.0},
                    "ros_rain_on_snow_mm": {"p50": 0.0},
                    "ros_source_rain_on_snow_mm": {"p50": 0.0},
                    "physical_continuity_probability": 1.0,
                    "physical_depth_threshold_probability": 1.0,
                    "physical_swe_threshold_probability": 1.0,
                    "physical_ros_severe_exclusion_probability": 1.0,
                    "physical_continuity_counts": {
                        "depth_pass": 500, "swe_pass": 500, "ros_severe_excluded": 500,
                        "joint_pass": 500, "ensemble_members": 500,
                    },
                    "swe_mm": {"p10": 100.0, "p50": 120.0, "p90": 140.0},
                }
                for horizon in main_module.ALERT_HORIZONS
            },
        }

    async def fake_prediction_persist(*args, **kwargs):
        return True

    monkeypatch.setattr(main_module, "forecast_bundle", fake_forecast)
    monkeypatch.setattr(main_module, "persist_weather_snapshot", fake_snapshot_persist)
    monkeypatch.setattr(main_module, "_snow_report_safe", fake_snow)
    monkeypatch.setattr(main_module, "_result", fake_result)
    monkeypatch.setattr(main_module, "persist_predictions", fake_prediction_persist)
    monkeypatch.setattr(main_module, "build_normalized_observations", lambda *args: [])
    monkeypatch.setattr(main_module, "sector_observation", lambda *args: {"observed_at": "2026-12-01T00:00:00Z"})

    predictions = client.get("/api/predictions?resort=formigal&mode=open_meteo")
    assert predictions.status_code == 200
    assert events.index("persist_snapshot") < events.index("simulate")
    p = predictions.json()
    assert p["weather_snapshot"]["persistence_status"] == "persisted"
    assert p["weather_snapshot"]["provenance_status"] == "valid"
    assert p["weather_snapshot"]["capture_id"]
    assert p["weather_snapshot"]["snapshot_sha256"]

    events.clear()
    alerts = client.get("/api/alerts?resort=formigal&mode=open_meteo")
    assert alerts.status_code == 200
    a = alerts.json()
    assert events.index("persist_snapshot") < events.index("simulate")
    assert a["weather_snapshot_id"] == p["weather_snapshot_id"]
    assert a["weather_snapshot"]["snapshot_sha256"] == p["weather_snapshot"]["snapshot_sha256"]
    assert a["weather_snapshot"]["provenance_status"] == p["weather_snapshot"]["provenance_status"]
    assert a["weather_snapshot"]["capture_id"]


def test_p4_snapshot_persistence_failure_returns_503_before_simulation(monkeypatch):
    client = TestClient(main_module.app)
    called = {"simulation": False}

    async def fake_forecast(lat, lon, mode):
        return _external_bundle()

    async def fail_snapshot_persist(bundle):
        raise RuntimeError("database down")

    async def fake_snow():
        return {"stale": False, "freshness": "fresh", "status": "ok"}

    async def fake_result(*args, **kwargs):
        called["simulation"] = True
        return {}

    monkeypatch.setattr(main_module, "forecast_bundle", fake_forecast)
    monkeypatch.setattr(main_module, "persist_weather_snapshot", fail_snapshot_persist)
    monkeypatch.setattr(main_module, "_snow_report_safe", fake_snow)
    monkeypatch.setattr(main_module, "_result", fake_result)

    response = client.get("/api/predictions?resort=formigal&mode=open_meteo")
    assert response.status_code == 503
    assert called["simulation"] is False
