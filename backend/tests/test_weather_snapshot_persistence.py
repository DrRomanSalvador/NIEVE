import hashlib
import json
import uuid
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

    cycle_id = str(uuid.uuid4())
    predictions = client.get(f"/api/predictions?resort=formigal&mode=open_meteo&cycle_id={cycle_id}")
    assert predictions.status_code == 200
    assert events.index("persist_snapshot") < events.index("simulate")
    p = predictions.json()
    assert p["weather_snapshot"]["persistence_status"] == "persisted"
    assert p["weather_snapshot"]["provenance_status"] == "valid"
    assert p["weather_snapshot"]["capture_id"]
    assert p["weather_snapshot"]["snapshot_sha256"]
    assert events.count("persist_snapshot") == 1
    capture_id = p["weather_snapshot"]["capture_id"]

    events.clear()
    alerts = client.get(f"/api/alerts?resort=formigal&mode=open_meteo&cycle_id={cycle_id}")
    assert alerts.status_code == 200
    a = alerts.json()
    assert "persist_snapshot" not in events
    assert a["weather_snapshot_id"] == p["weather_snapshot_id"]
    assert a["weather_snapshot"]["snapshot_sha256"] == p["weather_snapshot"]["snapshot_sha256"]
    assert a["weather_snapshot"]["provenance_status"] == p["weather_snapshot"]["provenance_status"]
    assert a["weather_snapshot"]["capture_id"] == capture_id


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


def test_p4_database_writes_are_one_explicit_transaction_and_concurrent_captures_are_distinct(monkeypatch):
    import asyncio
    import app.db as db_module
    from contextlib import asynccontextmanager

    class Cursor:
        def __init__(self, connection):
            self.connection = connection
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return False
        async def executemany(self, sql, rows):
            self.connection.hourly_rows += len(rows)

    class FakeConnection:
        def __init__(self):
            self.closed = False
            self.hourly_rows = 0
            self.capture_count = 0
            self.transactions = 0
            self.commits = 0
            self.rollbacks = 0
        @asynccontextmanager
        async def transaction(self):
            self.transactions += 1
            try:
                yield
            except Exception:
                self.rollbacks += 1
                raise
            else:
                self.commits += 1
        def cursor(self):
            return Cursor(self)
        async def execute(self, sql, params=None):
            if "SELECT COUNT(*) FROM weather_snapshot_hourly" in sql:
                return SimpleNamespace(fetchone=lambda: asyncio.sleep(0, result=(336,)))
            if "INSERT INTO weather_snapshot_capture" in sql:
                self.capture_count += 1
                return SimpleNamespace(fetchone=lambda: asyncio.sleep(0, result=(datetime(2026, 12, 1, tzinfo=timezone.utc),)))
            return SimpleNamespace(fetchone=lambda: asyncio.sleep(0, result=(None,)))

    fake = FakeConnection()
    async def initialized():
        return True
    monkeypatch.setattr(db_module, "_DATABASE_URL", "postgresql://test")
    monkeypatch.setattr(db_module, "_CONNECTION", fake)
    monkeypatch.setattr(db_module, "_SCHEMA_READY", True)
    monkeypatch.setattr(db_module, "_initialize_locked", initialized)

    first = _external_bundle()
    second = _external_bundle()
    async def run_concurrently():
        return await asyncio.gather(
            db_module.persist_weather_snapshot(first),
            db_module.persist_weather_snapshot(second),
        )
    results = asyncio.run(run_concurrently())
    assert len(results) == 2
    assert fake.transactions == fake.commits == 2
    assert fake.rollbacks == 0
    assert fake.hourly_rows == 672
    assert fake.capture_count == 2
    assert results[0]["snapshot_sha256"] == results[1]["snapshot_sha256"]
    assert results[0]["capture_id"] != results[1]["capture_id"]


def test_p4_transaction_rolls_back_if_capture_insert_fails(monkeypatch):
    import asyncio
    import app.db as db_module
    from contextlib import asynccontextmanager

    class Cursor:
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return False
        async def executemany(self, sql, rows):
            return None

    class FakeConnection:
        closed = False
        transactions = 0
        rollbacks = 0
        def __init__(self):
            self.transactions = 0
            self.rollbacks = 0
        @asynccontextmanager
        async def transaction(self):
            self.transactions += 1
            try:
                yield
            except Exception:
                self.rollbacks += 1
                raise
        def cursor(self):
            return Cursor()
        async def execute(self, sql, params=None):
            if "SELECT COUNT(*) FROM weather_snapshot_hourly" in sql:
                return SimpleNamespace(fetchone=lambda: asyncio.sleep(0, result=(336,)))
            if "INSERT INTO weather_snapshot_capture" in sql:
                raise RuntimeError("capture insert failed")
            return SimpleNamespace(fetchone=lambda: asyncio.sleep(0, result=(None,)))
        async def close(self):
            self.closed = True

    fake = FakeConnection()
    async def initialized():
        return True
    monkeypatch.setattr(db_module, "_DATABASE_URL", "postgresql://test")
    monkeypatch.setattr(db_module, "_CONNECTION", fake)
    monkeypatch.setattr(db_module, "_SCHEMA_READY", True)
    monkeypatch.setattr(db_module, "_initialize_locked", initialized)

    with pytest.raises(RuntimeError, match="simulation was not started"):
        asyncio.run(db_module.persist_weather_snapshot(_external_bundle()))
    assert fake.transactions == 1
    assert fake.rollbacks == 1


def test_p4_freshness_and_provider_are_required_for_valid_provenance():
    bundle = _external_bundle()
    bundle["metadata"]["source"] = "synthetic_demo"
    bundle["metadata"]["synthetic"] = True
    bundle["metadata"]["provenance_status"] = "valid"
    with pytest.raises(ValueError, match="fresh external Open-Meteo"):
        validate_weather_snapshot(bundle)


def test_open_meteo_naive_utc_hourly_timestamps_pass_snapshot_validation():
    from app.weather import _validate_open_meteo

    start = datetime(2026, 12, 13, tzinfo=timezone.utc)
    raw = {
        "time": [(start + timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(336)],
        "temperature_2m": [-2.0] * 336,
        "precipitation": [0.1] * 336,
        "rain": [0.0] * 336,
        "snowfall": [0.2] * 336,
        "wind_speed_10m": [8.0] * 336,
        "shortwave_radiation": [10.0] * 336,
    }
    rows = _validate_open_meteo(raw)
    assert rows[0]["time"] == "2026-12-13T00:00:00+00:00"
    assert rows[-1]["time"] == "2026-12-26T23:00:00+00:00"
    bundle = _attach_snapshot({
        "data": rows,
        "metadata": {
            "source": "open_meteo", "data_type": "forecast",
            "fetched_at": "2026-12-13T00:00:00+00:00",
            "is_live": True, "stale": False, "synthetic": False,
            "served_from_cache": False,
        },
        "raw_payload_bytes": json.dumps({"hourly": raw}).encode("utf-8"),
    }, 42.77, -0.36)
    validated = validate_weather_snapshot(bundle)
    assert len(validated["rows"]) == 336
    assert validated["rows"][0]["time"].endswith("+00:00")


def test_weather_exception_detail_redacts_database_url_and_secrets():
    import app.main as main_module

    original = main_module.os.environ.get("DATABASE_URL")
    try:
        main_module.os.environ["DATABASE_URL"] = "postgresql://user:password@db.example:5432/prod"
        detail = main_module._safe_weather_exception_detail(
            ValueError("invalid postgresql://user:password@db.example:5432/prod token=abc123")
        )
        assert "db.example" not in detail
        assert "password" not in detail
        assert "abc123" not in detail
        assert "[redacted-url]" in detail
    finally:
        if original is None:
            main_module.os.environ.pop("DATABASE_URL", None)
        else:
            main_module.os.environ["DATABASE_URL"] = original


# Commercial mode is fail-closed: it must never silently become synthetic demo data.
def test_open_meteo_mode_rejects_missing_commercial_key(monkeypatch):
    import asyncio
    import app.weather as weather_module

    monkeypatch.delenv("OPEN_METEO_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="commercial_api_key_not_configured"):
        asyncio.run(weather_module._forecast_bundle_raw(42.77, -0.36, "open_meteo"))


def test_open_meteo_mode_rejects_noncommercial_endpoint(monkeypatch):
    import asyncio
    import app.weather as weather_module

    monkeypatch.setenv("OPEN_METEO_API_KEY", "test-key-not-a-real-secret")
    monkeypatch.setenv("OPEN_METEO_BASE_URL", "https://api.open-meteo.com/v1/forecast")
    with pytest.raises(RuntimeError, match="commercial_endpoint_required"):
        asyncio.run(weather_module._forecast_bundle_raw(42.77, -0.36, "open_meteo"))


def test_open_meteo_weather_failure_returns_503_without_persisting_synthetic(monkeypatch):
    import asyncio
    from fastapi import HTTPException

    async def unavailable_forecast(*args, **kwargs):
        raise RuntimeError("provider unavailable")

    async def forbidden_persist(*args, **kwargs):
        raise AssertionError("unverified weather must not be persisted")

    monkeypatch.setattr(main_module, "forecast_bundle", unavailable_forecast)
    monkeypatch.setattr(main_module, "persist_weather_snapshot", forbidden_persist)
    with pytest.raises(HTTPException) as error:
        asyncio.run(main_module._weather_uncached("formigal", "open_meteo"))
    assert error.value.status_code == 503
    assert "synthetic fallback is disabled" in error.value.detail


def test_open_meteo_weather_rejects_synthetic_provenance_before_persistence(monkeypatch):
    import asyncio
    from fastapi import HTTPException

    async def synthetic_forecast(*args, **kwargs):
        return _attach_snapshot({
            "data": _rows(),
            "metadata": {"source": "synthetic_demo", "data_type": "synthetic_estimate", "synthetic": True},
            "raw_payload_bytes": None,
        }, 42.77, -0.36)

    async def forbidden_persist(*args, **kwargs):
        raise AssertionError("synthetic weather must not be persisted in commercial mode")

    monkeypatch.setattr(main_module, "forecast_bundle", synthetic_forecast)
    monkeypatch.setattr(main_module, "persist_weather_snapshot", forbidden_persist)
    with pytest.raises(HTTPException) as error:
        asyncio.run(main_module._weather_uncached("formigal", "open_meteo"))
    assert error.value.status_code == 503
    assert "provenance check failed" in error.value.detail
