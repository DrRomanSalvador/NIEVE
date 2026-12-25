import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app import ingestion_scheduler as scheduler


def test_scheduler_is_disabled_by_default(monkeypatch):
    monkeypatch.delenv("INGESTION_SCHEDULER_ENABLED", raising=False)
    scheduler._worker_task = None
    scheduler._stop_event = None
    asyncio.run(scheduler.start_scheduler())
    assert scheduler._worker_task is None
    assert scheduler._stop_event is None


def test_fingerprint_is_canonical_and_stable():
    assert scheduler._fingerprint({"b": 2, "a": 1}) == scheduler._fingerprint({"a": 1, "b": 2})


def test_status_retains_last_valid_product_when_provider_degrades(monkeypatch):
    scheduler._state.clear()
    scheduler._set_status("sentinel-2-l2a", status="ONLINE", product_id="S2A_TEST",
                          observed_at="2026-12-13T10:00:00Z",
                          fetched_at="2026-12-13T10:05:00+00:00", digest="a" * 64)
    scheduler._set_status("sentinel-2-l2a", status="DEGRADED", error="TimeoutError")
    current = scheduler._snapshot_status()["sentinel-2-l2a"]
    assert current["product_id"] == "S2A_TEST"
    assert current["payload_sha256"] == "a" * 64
    assert current["last_success_at"] == "2026-12-13T10:05:00+00:00"
    assert current["observed_at"] == "2026-12-13T10:00:00Z"
    assert current["status"] == "DEGRADED"


def test_aemet_without_key_is_unconfigured_not_failure(monkeypatch):
    monkeypatch.delenv("AEMET_API_KEY", raising=False)
    scheduler._state.clear()
    result = asyncio.run(scheduler.ingest_aemet())
    assert result == {"status": "UNCONFIGURED", "detail": "UNCONFIGURED_API_KEY"}
    assert scheduler._snapshot_status()["aemet"]["status"] == "UNCONFIGURED"


def test_saih_without_verified_feed_is_unconfigured(monkeypatch):
    monkeypatch.delenv("SAIH_EBRO_FEED_URL", raising=False)
    monkeypatch.setattr(scheduler, "SAIH_URL", None)
    scheduler._state.clear()
    result = asyncio.run(scheduler.ingest_saih())
    assert result["status"] == "UNCONFIGURED"
    assert "not guessed" in result["detail"]


def test_copernicus_no_scene_is_not_a_provider_failure(monkeypatch):
    class Response:
        def raise_for_status(self): pass
        def json(self): return {"features": []}

    class Client:
        def __init__(self, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def post(self, *args, **kwargs): return Response()

    monkeypatch.setattr(scheduler.httpx, "AsyncClient", Client)
    scheduler._state.clear()
    result = asyncio.run(scheduler.discover_copernicus("sentinel-2-l2a"))
    assert result == {"status": "NO_NEW_SCENE", "items": 0}
    assert scheduler._snapshot_status()["sentinel-2-l2a"]["status"] == "NO_NEW_SCENE"


def test_status_endpoint_exposes_intervals_and_configuration(monkeypatch):
    from fastapi.testclient import TestClient
    from fastapi import FastAPI

    app = FastAPI()
    app.include_router(scheduler.router)
    monkeypatch.setenv("INGESTION_SCHEDULER_ENABLED", "true")
    monkeypatch.delenv("AEMET_API_KEY", raising=False)
    monkeypatch.delenv("SAIH_EBRO_FEED_URL", raising=False)
    response = TestClient(app).get("/api/ingestion/status")
    assert response.status_code == 200
    payload = response.json()
    assert payload["interval_seconds"]["observations"] == 3600
    assert payload["interval_seconds"]["weather"] == 21600
    assert payload["interval_seconds"]["satellite"] == 86400
    assert payload["aemet_api_key_configured"] is False
    assert payload["saih_feed_configured"] is False



def test_hourly_observation_cycle_calls_both_station_aemet_adapter(monkeypatch):
    calls = []

    async def fake_observations():
        calls.append("aemet_9445L_9451F")
        return {"status": "ONLINE", "stations": 2}

    monkeypatch.setattr(scheduler, "ingest_aemet_station_observations", fake_observations)
    result = asyncio.run(scheduler.run_hourly_observation_cycle())

    assert calls == ["aemet_9445L_9451F"]
    assert result == {"status": "ONLINE", "stations": 2}


def test_open_meteo_cycle_persists_exactly_336_real_rows(monkeypatch):
    monkeypatch.setenv("OPEN_METEO_API_KEY", "fixture-key")
    monkeypatch.setenv("OPEN_METEO_BASE_URL", "https://customer-api.open-meteo.com/v1/forecast")
    now = datetime.now(timezone.utc).isoformat()
    rows = [{"time": now, "temperature_c": -2.0, "precip_mm": 0.0, "rain_mm": 0.0,
             "snowfall_cm": 0.0, "wind_kmh": 12.0, "radiation_wm2": 0.0}
            for _ in range(336)]
    bundle = {"data": rows, "metadata": {"source": "open_meteo", "synthetic": False,
              "stale": False, "fetched_at": now, "snapshot_id": "b" * 24,
              "snapshot_sha256": "c" * 64, "capture_id": "capture-1"}}
    persisted = []
    async def fake_forecast(*args):
        return {"data": list(rows), "metadata": dict(bundle["metadata"])}
    async def fake_persist(payload):
        persisted.append(payload)
        return {"persistence_status": "persisted"}
    async def fake_obs(items):
        return {"persisted": True, "attempted": len(items)}
    monkeypatch.setattr(scheduler, "forecast_bundle", fake_forecast)
    monkeypatch.setattr(scheduler, "persist_weather_snapshot", fake_persist)
    monkeypatch.setattr(scheduler, "persist_normalized_observations", fake_obs)
    scheduler._state.clear()
    result = asyncio.run(scheduler.ingest_open_meteo("formigal"))
    assert result["status"] == "ONLINE"
    assert result["persisted"] is True
    assert len(persisted[0]["data"]) == 336
    assert scheduler._snapshot_status()["open_meteo_formigal"]["status"] == "ONLINE"


def test_open_meteo_error_detail_is_not_corrupted_when_api_key_is_absent(monkeypatch):
    monkeypatch.delenv("OPEN_METEO_API_KEY", raising=False)
    monkeypatch.delenv("PILOT_COMMERCIAL_MODE", raising=False)

    async def failing_forecast(*args):
        raise RuntimeError("commercial_weather_unavailable:ConnectError; synthetic fallback disabled")

    monkeypatch.setattr(scheduler, "forecast_bundle", failing_forecast)
    scheduler._state.clear()
    result = asyncio.run(scheduler.ingest_open_meteo("formigal"))

    assert result["status"] == "UNAVAILABLE"
    assert result["detail"] == "commercial_weather_unavailable:ConnectError; synthetic fallback disabled"


def test_open_meteo_synthetic_fallback_is_never_persisted(monkeypatch):
    async def fake_forecast(*args):
        return {"data": [{"time": "2026-12-14T00:00:00+00:00"}] * 336,
                "metadata": {"source": "synthetic_demo", "synthetic": True}}
    async def should_not_persist(_):
        pytest.fail("synthetic bundle must not be persisted by scheduled ingestion")
    monkeypatch.setattr(scheduler, "forecast_bundle", fake_forecast)
    monkeypatch.setattr(scheduler, "persist_weather_snapshot", should_not_persist)
    scheduler._state.clear()
    result = asyncio.run(scheduler.ingest_open_meteo("formigal"))
    assert result["persisted"] is False
    assert result["status"] == "UNAVAILABLE"


def test_stale_open_meteo_bundle_is_not_persisted_as_new_capture(monkeypatch):
    monkeypatch.setenv("OPEN_METEO_API_KEY", "fixture-key")
    monkeypatch.setenv("OPEN_METEO_BASE_URL", "https://customer-api.open-meteo.com/v1/forecast")
    now = datetime.now(timezone.utc).isoformat()
    rows = [{"time": now, "temperature_c": -2.0, "precip_mm": 0.0, "rain_mm": 0.0,
             "snowfall_cm": 0.0, "wind_kmh": 12.0, "radiation_wm2": 0.0}
            for _ in range(336)]
    async def fake_forecast(*args):
        return {"data": rows, "metadata": {"source": "open_meteo", "synthetic": False,
                "stale": True, "fetched_at": now, "snapshot_id": "d" * 24,
                "snapshot_sha256": "e" * 64}}
    async def should_not_persist(_):
        pytest.fail("stale provider cache must not create a new persisted capture")
    monkeypatch.setattr(scheduler, "forecast_bundle", fake_forecast)
    monkeypatch.setattr(scheduler, "persist_weather_snapshot", should_not_persist)
    scheduler._state.clear()
    result = asyncio.run(scheduler.ingest_open_meteo("formigal"))
    assert result["status"] == "DEGRADED"
    assert result["persisted"] is False
    assert scheduler._snapshot_status()["open_meteo_formigal"]["status"] == "DEGRADED"


def test_copernicus_unchanged_latest_item_reports_no_new_scene(monkeypatch):
    class Response:
        def raise_for_status(self): pass
        def json(self):
            return {"features": [{"id": "S2A_FIXED_ITEM", "properties": {"datetime": "2026-12-13T10:00:00Z"},
                                  "assets": {"B03": {}, "B11": {}, "SCL": {}}}]}
    class Client:
        def __init__(self, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def post(self, *args, **kwargs): return Response()
    monkeypatch.setattr(scheduler.httpx, "AsyncClient", Client)
    scheduler._state.clear()
    asyncio.run(scheduler.discover_copernicus("sentinel-2-l2a"))
    second = asyncio.run(scheduler.discover_copernicus("sentinel-2-l2a"))
    assert second["status"] == "NO_NEW_SCENE"


def test_ingestion_scope_covers_both_aramon_resorts():
    assert set(scheduler.RESORTS) == {"formigal", "panticosa"}


def test_status_endpoint_includes_database_backed_nwp_persistence(monkeypatch):
    from fastapi.testclient import TestClient
    from fastapi import FastAPI

    async def fake_nwp_status():
        return {
            "status": "schema_missing",
            "detail": "nwp_migration_not_applied",
            "missing_tables": ["nwp_forecast_run", "nwp_forecast_value"],
            "runs_count": None,
            "values_count": None,
        }

    monkeypatch.setattr(scheduler, "nwp_persistence_status", fake_nwp_status)
    app = FastAPI()
    app.include_router(scheduler.router)
    response = TestClient(app).get("/api/ingestion/status")
    assert response.status_code == 200
    assert response.json()["nwp_persistence"]["status"] == "schema_missing"
    assert response.json()["nwp_persistence"]["missing_tables"] == [
        "nwp_forecast_run", "nwp_forecast_value"
    ]


def test_metno_cycle_fetches_both_resorts_and_claims_request_markers(monkeypatch):
    calls, claims = [], []

    async def fake_metno(resort):
        calls.append(resort)
        return {"status": "ONLINE", "resort": resort}

    def fake_claim(source, *, interval_seconds, source_url=None, extra=None):
        claims.append((source, interval_seconds, extra or {}))
        return True

    monkeypatch.setattr(scheduler.continuous_store, "get", lambda source, **kwargs: None)
    monkeypatch.setattr(scheduler.continuous_store, "claim_request", fake_claim)
    monkeypatch.setattr(scheduler, "ingest_metno_forecast", fake_metno)
    result = asyncio.run(scheduler.run_metno_cycle())

    assert calls == ["formigal", "panticosa"]
    assert [item[0] for item in claims] == [
        "metno_locationforecast_formigal", "metno_locationforecast_panticosa"
    ]
    assert all(item[1] == scheduler.METNO_INTERVAL for item in claims)
    assert all(item[2]["provider_minimum_interval_seconds"] == 3 * 60 * 60 for item in claims)
    assert all(item[2]["request_started_at"] for item in claims)
    assert [item["status"] for item in result["results"]] == ["ONLINE", "ONLINE"]


def test_metno_cycle_skips_recent_request_after_process_restart(monkeypatch):
    now = datetime(2026, 12, 24, 16, 0, tzinfo=timezone.utc)
    calls, claims = [], []
    records = {
        "metno_locationforecast_formigal": {
            "fetched_at": (now - timedelta(minutes=20)).isoformat()
        },
        "metno_locationforecast_panticosa": {
            "fetched_at": (now - timedelta(hours=4)).isoformat()
        },
    }

    async def fake_metno(resort):
        calls.append(resort)
        return {"status": "ONLINE", "resort": resort}

    def fake_claim(source, *, interval_seconds, source_url=None, extra=None):
        claims.append(source)
        return source.endswith("panticosa")

    monkeypatch.setattr(scheduler, "_now", lambda: now)
    monkeypatch.setattr(scheduler.continuous_store, "get", lambda source, **kwargs: records.get(source))
    monkeypatch.setattr(scheduler.continuous_store, "claim_request", fake_claim)
    monkeypatch.setattr(scheduler, "ingest_metno_forecast", fake_metno)
    result = asyncio.run(scheduler.run_metno_cycle())

    assert calls == ["panticosa"]
    assert claims == ["metno_locationforecast_formigal", "metno_locationforecast_panticosa"]
    assert [item["status"] for item in result["results"]] == [
        "SKIPPED_PROVIDER_INTERVAL", "ONLINE"
    ]


def test_metno_cycle_fails_closed_when_cooldown_state_is_unavailable(monkeypatch):
    calls = []

    async def fake_metno(resort):
        calls.append(resort)
        return {"status": "ONLINE", "resort": resort}

    def unavailable(*args, **kwargs):
        raise RuntimeError("database unavailable")

    monkeypatch.setattr(scheduler.continuous_store, "get", unavailable)
    monkeypatch.setattr(scheduler, "ingest_metno_forecast", fake_metno)
    result = asyncio.run(scheduler.run_metno_cycle())

    assert calls == []
    assert [item["status"] for item in result["results"]] == [
        "SKIPPED_COOLDOWN_STATE_UNAVAILABLE",
        "SKIPPED_COOLDOWN_STATE_UNAVAILABLE",
    ]


def test_metno_refresh_interval_respects_provider_minimum():
    assert scheduler.METNO_INTERVAL >= 3 * 60 * 60


def test_status_endpoint_reports_scheduler_disabled_by_default(monkeypatch):
    from fastapi.testclient import TestClient
    from fastapi import FastAPI

    monkeypatch.delenv("INGESTION_SCHEDULER_ENABLED", raising=False)
    app = FastAPI()
    app.include_router(scheduler.router)
    response = TestClient(app).get("/api/ingestion/status")
    assert response.status_code == 200
    assert response.json()["scheduler_enabled"] is False
    assert response.json()["interval_seconds"]["metno"] >= 3 * 60 * 60



def test_mvp_ingestion_cycle_persists_continuous_source_snapshots(monkeypatch):
    calls = []

    async def fake_official(*, include_satellite):
        calls.append(("official", include_satellite))
        return {"status": "ONLINE"}

    async def fake_continuous(*, include_satellite, include_weather):
        calls.append(("continuous", include_satellite, include_weather))
        return {"online_or_degraded_count": 4}

    monkeypatch.setattr(scheduler, "run_ingestion_cycle", fake_official)
    monkeypatch.setattr(scheduler, "run_continuous_cycle", fake_continuous)

    result = asyncio.run(scheduler.run_mvp_ingestion_cycle(include_satellite=True))

    assert calls == [("continuous", True, False), ("official", True)]
    assert result["continuous"]["online_or_degraded_count"] == 4
    assert result["official"]["status"] == "ONLINE"


def test_public_open_meteo_cycle_persists_336_real_rows(monkeypatch):
    monkeypatch.delenv("OPEN_METEO_API_KEY", raising=False)
    monkeypatch.delenv("OPEN_METEO_BASE_URL", raising=False)
    now = datetime.now(timezone.utc).isoformat()
    rows = [{"time": now, "temperature_c": -2.0, "precip_mm": 0.1, "rain_mm": 0.0,
             "snowfall_cm": 0.2, "wind_kmh": 12.0, "radiation_wm2": 40.0}
            for _ in range(336)]
    persisted = []

    async def fake_forecast(lat, lon, mode):
        assert mode == "public"
        return {"data": list(rows), "metadata": {
            "source": "open_meteo_public", "synthetic": False, "stale": False,
            "fetched_at": now, "snapshot_id": "f" * 24,
            "snapshot_sha256": "e" * 64, "capture_id": "public-capture",
        }}

    async def fake_persist(bundle):
        persisted.append(bundle)
        return {"persistence_status": "persisted"}

    async def fake_observations(records):
        return {"persisted": True, "attempted": len(records)}

    monkeypatch.setattr(scheduler, "forecast_bundle", fake_forecast)
    monkeypatch.setattr(scheduler, "persist_weather_snapshot", fake_persist)
    monkeypatch.setattr(scheduler, "build_normalized_observations", lambda *args: [{"source": "open_meteo_public"}])
    monkeypatch.setattr(scheduler, "persist_normalized_observations", fake_observations)
    scheduler._state.clear()

    result = asyncio.run(scheduler.ingest_open_meteo("formigal"))

    assert result["status"] == "ONLINE"
    assert result["persisted"] is True
    assert len(persisted[0]["data"]) == 336
    assert scheduler._snapshot_status()["open_meteo_formigal"]["status"] == "ONLINE"


def test_ecmwf_refuses_archive_when_configured_mount_is_not_mounted(monkeypatch, tmp_path):
    monkeypatch.setenv("ECMWF_OPEN_DATA_ENABLED", "true")
    monkeypatch.setenv("ECMWF_REQUIRE_RAW_ARCHIVE", "true")
    monkeypatch.setenv("ECMWF_RAW_ARCHIVE_MOUNT", str(tmp_path))
    monkeypatch.setenv("ECMWF_RAW_ARCHIVE_DIR", str(tmp_path / "ecmwf" / "raw"))
    monkeypatch.setattr(Path, "is_mount", lambda self: False)
    monkeypatch.setattr(
        scheduler, "fetch_ecmwf_open_data",
        lambda *args, **kwargs: pytest.fail("provider must not be called for ephemeral storage"),
    )
    scheduler._state.clear()
    result = asyncio.run(scheduler.ingest_ecmwf())
    assert result["status"] == "UNAVAILABLE"
    assert result["detail"] == "raw_archive_required_but_unavailable:MOUNT_NOT_VERIFIED"


def test_ecmwf_refuses_archive_outside_verified_mount(monkeypatch, tmp_path):
    mount = tmp_path / "mounted"
    mount.mkdir()
    outside = tmp_path / "outside" / "ecmwf"
    monkeypatch.setenv("ECMWF_OPEN_DATA_ENABLED", "true")
    monkeypatch.setenv("ECMWF_REQUIRE_RAW_ARCHIVE", "true")
    monkeypatch.setenv("ECMWF_RAW_ARCHIVE_MOUNT", str(mount))
    monkeypatch.setenv("ECMWF_RAW_ARCHIVE_DIR", str(outside))
    monkeypatch.setattr(Path, "is_mount", lambda self: self == mount.resolve())
    monkeypatch.setattr(
        scheduler, "fetch_ecmwf_open_data",
        lambda *args, **kwargs: pytest.fail("provider must not be called outside the mounted volume"),
    )
    scheduler._state.clear()
    result = asyncio.run(scheduler.ingest_ecmwf())
    assert result["status"] == "UNAVAILABLE"
    assert result["detail"] == "raw_archive_required_but_unavailable:MOUNT_NOT_VERIFIED"


def test_ecmwf_archive_pruning_removes_only_expired_nieve_files(monkeypatch, tmp_path):
    import json
    from datetime import timedelta

    monkeypatch.setenv("ECMWF_RAW_ARCHIVE_RETENTION_DAYS", "5")
    old_name = "ifs-oper-fc-google-2026120100-old.grib2"
    fresh_name = "ifs-oper-fc-google-2026121700-fresh.grib2"
    foreign_name = "foreign-source-file.grib2"
    old_path = tmp_path / old_name
    fresh_path = tmp_path / fresh_name
    foreign_path = tmp_path / foreign_name
    old_path.write_bytes(b"old")
    fresh_path.write_bytes(b"fresh")
    foreign_path.write_bytes(b"foreign")

    def write_manifest(raw_name, retrieved_at, source_id="ECMWF_OPEN_DATA"):
        manifest_path = (tmp_path / raw_name).with_suffix(".grib2.json")
        manifest_path.write_text(json.dumps({
            "source_id": source_id,
            "file": raw_name,
            "retrieved_at_utc": retrieved_at.isoformat(),
            "bytes": (tmp_path / raw_name).stat().st_size,
            "sha256": "0" * 64,
        }), encoding="utf-8")
        return manifest_path

    old_manifest = write_manifest(old_name, datetime.now(timezone.utc) - timedelta(days=10))
    fresh_manifest = write_manifest(fresh_name, datetime.now(timezone.utc))
    foreign_manifest = write_manifest(
        foreign_name, datetime.now(timezone.utc) - timedelta(days=20), source_id="OTHER"
    )

    result = scheduler._prune_ecmwf_raw_archive(tmp_path)

    assert result["removed_files"] == 1
    assert result["removed_bytes"] == 3
    assert not old_path.exists() and not old_manifest.exists()
    assert fresh_path.exists() and fresh_manifest.exists()
    assert foreign_path.exists() and foreign_manifest.exists()


def test_ecmwf_refuses_download_when_mount_configuration_is_missing(monkeypatch, tmp_path):
    monkeypatch.setenv("ECMWF_OPEN_DATA_ENABLED", "true")
    monkeypatch.setenv("ECMWF_REQUIRE_RAW_ARCHIVE", "true")
    monkeypatch.setenv("ECMWF_RAW_ARCHIVE_DIR", str(tmp_path / "ecmwf" / "raw"))
    monkeypatch.delenv("ECMWF_RAW_ARCHIVE_MOUNT", raising=False)
    monkeypatch.setattr(
        scheduler, "fetch_ecmwf_open_data",
        lambda *args, **kwargs: pytest.fail("provider must not be called without mount configuration"),
    )
    scheduler._state.clear()
    result = asyncio.run(scheduler.ingest_ecmwf())
    assert result["status"] == "UNAVAILABLE"
    assert result["detail"] == "raw_archive_required_but_unavailable:MOUNT_CONFIGURATION_INCOMPLETE"


def test_ecmwf_persists_nwp_values_in_degraded_mode_without_raw_archive(monkeypatch):
    monkeypatch.setenv("ECMWF_OPEN_DATA_ENABLED", "true")
    monkeypatch.setenv("GFS_STRATOSPHERE_ENABLED", "false")
    monkeypatch.setenv("ECMWF_REQUIRE_RAW_ARCHIVE", "false")
    monkeypatch.delenv("ECMWF_RAW_ARCHIVE_MOUNT", raising=False)
    monkeypatch.delenv("ECMWF_RAW_ARCHIVE_DIR", raising=False)
    fetched = []
    persisted = []

    async def fake_fetch(lat, lon, *, raw_archive_dir, transport_mirror):
        fetched.append((raw_archive_dir, transport_mirror))
        return {
            "status": "AVAILABLE",
            "persistable": True,
            "transport_mirror": "google",
            "run_issued_at_utc": "2026-12-17T00:00:00+00:00",
            "retrieved_at_utc": "2026-12-17T01:00:00+00:00",
            "runs": [{"raw_bytes": 100, "raw_sha256": "a" * 64}],
        }

    async def fake_persist(bundle):
        persisted.append(bundle)
        return {"persisted": True, "runs": 3, "values": 12}

    monkeypatch.setattr(scheduler, "fetch_ecmwf_open_data", fake_fetch)
    monkeypatch.setattr(scheduler, "persist_nwp_forecast_bundle", fake_persist)
    scheduler._state.clear()

    result = asyncio.run(scheduler.ingest_ecmwf())

    assert fetched == [(None, "google")]
    assert len(persisted) == 1
    assert result["status"] == "DEGRADED"
    assert result["persisted"] is True
    assert result["nwp_persisted"] is True
    assert result["raw_archive_persisted"] is False
    assert result["raw_archive_status"] == "NOT_CONFIGURED"
    assert scheduler._snapshot_status()["ecmwf_open_data"]["last_success_at"] is not None


def test_ecmwf_falls_back_to_next_official_mirror_and_persists_verified_bundle(monkeypatch, tmp_path):
    import hashlib
    import json

    mount = tmp_path / "persistent"
    mount.mkdir()
    archive_dir = mount / "ecmwf" / "raw"
    monkeypatch.setenv("ECMWF_OPEN_DATA_ENABLED", "true")
    monkeypatch.setenv("ECMWF_RAW_ARCHIVE_MOUNT", str(mount))
    monkeypatch.setenv("ECMWF_RAW_ARCHIVE_DIR", str(archive_dir))
    monkeypatch.setenv("ECMWF_OPEN_DATA_MIRRORS", "google,aws")
    monkeypatch.setattr(Path, "is_mount", lambda self: self == mount.resolve())

    attempts = []
    persisted = []
    payload = b"verified-raw-grib-from-aws"
    raw_name = "ifs-oper-fc-aws-2026121700-fixture.grib2"
    raw_sha = hashlib.sha256(payload).hexdigest()

    async def fake_fetch(lat, lon, *, raw_archive_dir, transport_mirror):
        attempts.append(transport_mirror)
        if transport_mirror == "google":
            partial = raw_archive_dir / "ifs-oper-fc-google-partial.grib2"
            partial.write_bytes(b"partial-google-download")
            partial.with_suffix(partial.suffix + ".json").write_text(
                json.dumps({"file": partial.name, "transport_mirror": "google"}),
                encoding="utf-8",
            )
            return {"status": "UNAVAILABLE", "persistable": False, "runs": []}
        raw_path = raw_archive_dir / raw_name
        raw_path.write_bytes(payload)
        manifest = {
            "file": raw_name,
            "bytes": len(payload),
            "sha256": raw_sha,
            "transport_mirror": "aws",
        }
        raw_path.with_suffix(raw_path.suffix + ".json").write_text(
            json.dumps(manifest), encoding="utf-8"
        )
        return {
            "status": "AVAILABLE",
            "persistable": True,
            "transport_mirror": "aws",
            "run_issued_at_utc": "2026-12-17T00:00:00+00:00",
            "retrieved_at_utc": "2026-12-17T01:00:00+00:00",
            "runs": [{
                "raw_archive_file": raw_name,
                "raw_bytes": len(payload),
                "raw_sha256": raw_sha,
            }],
        }

    async def fake_persist(bundle):
        persisted.append(bundle)
        return {"persisted": True, "runs": 3, "values": 12}

    monkeypatch.setattr(scheduler, "fetch_ecmwf_open_data", fake_fetch)
    monkeypatch.setattr(scheduler, "persist_nwp_forecast_bundle", fake_persist)
    scheduler._state.clear()

    result = asyncio.run(scheduler.ingest_ecmwf())

    assert attempts == ["google", "aws"]
    assert not (archive_dir / "ifs-oper-fc-google-partial.grib2").exists()
    assert result["status"] == "ONLINE"
    assert result["persisted"] is True
    assert result["transport_mirror"] == "aws"
    assert persisted[0]["transport_mirror"] == "aws"
    assert scheduler._snapshot_status()["ecmwf_open_data"]["status"] == "ONLINE"


def test_ingestion_scheduler_has_verified_coordinates_for_both_resorts():
    assert scheduler.RESORTS == {
        "formigal": (42.77, -0.36),
        "panticosa": (42.7044444, -0.2752778),
    }


def test_six_hour_cycle_schedules_weather_and_satellite_for_both_resorts(monkeypatch):
    calls = []

    async def fake_weather(resort):
        calls.append(("weather", resort))
        return {"status": "ONLINE", "resort": resort}

    async def fake_aemet():
        return {"status": "UNCONFIGURED"}

    async def fake_saih():
        return {"status": "UNCONFIGURED"}

    async def fake_satellite(collection, resort="formigal"):
        calls.append((collection, resort))
        return {"status": "NO_NEW_SCENE"}

    monkeypatch.setattr(scheduler, "ingest_open_meteo", fake_weather)
    monkeypatch.setattr(scheduler, "ingest_aemet", fake_aemet)
    monkeypatch.setattr(scheduler, "ingest_saih", fake_saih)
    monkeypatch.setattr(scheduler, "discover_copernicus", fake_satellite)
    monkeypatch.setenv("ECMWF_OPEN_DATA_ENABLED", "false")

    asyncio.run(scheduler.run_ingestion_cycle(include_satellite=True))

    assert ("weather", "formigal") not in calls
    assert ("weather", "panticosa") not in calls
    assert ("sentinel-2-l2a", "formigal") in calls
    assert ("sentinel-1-grd", "formigal") in calls
    assert ("sentinel-2-l2a", "panticosa") in calls
    assert ("sentinel-1-grd", "panticosa") in calls


def test_noaa_gfs_stratosphere_ingestion_persists_global_forecast_diagnostics(monkeypatch):
    scheduler._state.pop("noaa_gfs_stratosphere_10hpa", None)
    monkeypatch.setenv("GFS_STRATOSPHERE_ENABLED", "true")
    values = []
    for step in (0, 24):
        values.append({
            "parameter": "u", "lead_hours": step, "value": -1.0,
            "valid_at_utc": f"2026-12-24T12:00:00+00:00",
        })
    bundle = {
        "status": "AVAILABLE", "persistable": True,
        "source_id": "NOAA_GFS_STRATOSPHERE_10HPA", "model_id": "gfs",
        "run_issued_at_utc": "2026-12-24T12:00:00+00:00",
        "retrieved_at_utc": "2026-12-24T20:00:00+00:00",
        "source_url": "https://nomads.ncep.noaa.gov/gribfilter.php?ds=gfs_0p25b",
        "raw_sha256": "a" * 64, "raw_bytes": 1000, "values": values,
    }
    monkeypatch.setattr(scheduler, "fetch_stratospheric_forecast",
                        lambda **kwargs: asyncio.sleep(0, result=bundle))
    monkeypatch.setattr(scheduler, "persist_stratospheric_bundle",
                        lambda value: {"persisted": True, "status": "PERSISTED", "values": 60})
    captured = []
    monkeypatch.setattr(scheduler.continuous_store, "put",
                        lambda source, payload, **kwargs: captured.append((source, payload, kwargs)))
    result = asyncio.run(scheduler.ingest_noaa_gfs_stratosphere())
    assert result["persisted"] is True
    assert result["status"] == "DEGRADED"  # decoded rows persisted; raw GRIB not retained
    assert captured[0][0] == "noaa_gfs_stratosphere_10hpa"
    assert captured[0][1]["forecast_only"] is True
    assert captured[0][1]["values"][0]["wind_regime_signal"] == "FORECAST_EASTERLY_WIND_REVERSAL_SIGNAL"
    assert captured[0][1]["raw_archive_status"] == "NOT_RETAINED"
    scheduler._state.pop("noaa_gfs_stratosphere_10hpa", None)


def test_noaa_gfs_stratosphere_is_disabled_with_gfs_feature_flag(monkeypatch):
    scheduler._state.pop("noaa_gfs_stratosphere_10hpa", None)
    monkeypatch.setenv("GFS_STRATOSPHERE_ENABLED", "false")
    result = asyncio.run(scheduler.ingest_noaa_gfs_stratosphere())
    assert result == {"status": "DISABLED", "persisted": False}
    scheduler._state.pop("noaa_gfs_stratosphere_10hpa", None)


def test_noaa_gfs_stratosphere_respects_six_hour_acquisition_interval(monkeypatch):
    from datetime import datetime, timezone
    monkeypatch.setenv("GFS_STRATOSPHERE_ENABLED", "true")
    monkeypatch.setenv("GFS_STRATOSPHERE_MIN_INTERVAL_SECONDS", "21600")
    now = datetime(2026, 12, 24, 21, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(scheduler, "_now", lambda: now)
    scheduler._state["noaa_gfs_stratosphere_10hpa"] = {
        "fetched_at": "2026-12-24T18:00:00+00:00"
    }
    result = asyncio.run(scheduler.ingest_noaa_gfs_stratosphere())
    assert result["status"] == "SKIPPED_RECENT_ATTEMPT"
    assert result["retry_after_seconds"] == 10800
    scheduler._state.pop("noaa_gfs_stratosphere_10hpa", None)


def test_noaa_gfs_ingestion_failure_is_persisted_as_source_status(monkeypatch):
    scheduler._state.pop("noaa_gfs_stratosphere_10hpa", None)
    monkeypatch.setenv("GFS_STRATOSPHERE_ENABLED", "true")

    async def fail_fetch():
        raise RuntimeError("NOAA NOMADS test failure")

    captured = []
    monkeypatch.setattr(scheduler, "fetch_stratospheric_forecast", fail_fetch)
    monkeypatch.setattr(
        scheduler.continuous_store, "put",
        lambda source, payload, **kwargs: captured.append((source, payload, kwargs)),
    )
    result = asyncio.run(scheduler.ingest_noaa_gfs_stratosphere())
    assert result["persisted"] is False
    assert result["status"] == "UNAVAILABLE"
    assert captured[0][0] == "noaa_gfs_stratosphere_10hpa"
    assert captured[0][1] is None
    assert captured[0][2]["status"] == "UNAVAILABLE"
    assert captured[0][2]["extra"]["error_type"] == "RuntimeError"
    assert captured[0][2]["source_url"] == "https://nomads.ncep.noaa.gov/gribfilter.php?ds=gfs_0p25"
    scheduler._state.pop("noaa_gfs_stratosphere_10hpa", None)



def test_noaa_gfs_failure_preserves_degraded_status_when_postgres_has_last_success(monkeypatch):
    scheduler._state.pop("noaa_gfs_stratosphere_10hpa", None)
    monkeypatch.setenv("GFS_STRATOSPHERE_ENABLED", "true")

    async def fail_fetch():
        raise RuntimeError("NOAA retry failed")

    captured = []
    monkeypatch.setattr(scheduler, "fetch_stratospheric_forecast", fail_fetch)
    monkeypatch.setattr(
        scheduler.continuous_store, "get",
        lambda *args, **kwargs: {"last_success_at": "2026-12-25T08:04:48+00:00"},
    )
    monkeypatch.setattr(
        scheduler.continuous_store, "put",
        lambda source, payload, **kwargs: captured.append((source, payload, kwargs)),
    )
    result = asyncio.run(scheduler.ingest_noaa_gfs_stratosphere())

    assert result["status"] == "DEGRADED"
    assert result["persisted"] is False
    assert captured[0][2]["status"] == "DEGRADED"
    scheduler._state.pop("noaa_gfs_stratosphere_10hpa", None)


def test_noaa_gfs_persistence_error_detail_is_preserved_in_source_status(monkeypatch):
    scheduler._state.pop("noaa_gfs_stratosphere_10hpa", None)
    monkeypatch.setenv("GFS_STRATOSPHERE_ENABLED", "true")
    values = []
    for step in (24,):
        for parameter in ("u", "t", "z", "z_wave2"):
            values.append({
                "parameter": parameter, "lead_hours": step, "value": 1.0,
                "valid_at_utc": "2026-12-25T01:00:00+00:00",
            })
    bundle = {
        "status": "AVAILABLE", "persistable": True,
        "source_id": "NOAA_GFS_STRATOSPHERE_10HPA", "model_id": "gfs",
        "run_issued_at_utc": "2026-12-25T00:00:00+00:00",
        "retrieved_at_utc": "2026-12-25T08:00:00+00:00",
        "source_url": "https://nomads.ncep.noaa.gov/gribfilter.php?ds=gfs_0p25",
        "raw_sha256": "b" * 64, "raw_bytes": 1000, "values": values,
    }
    async def fake_fetch():
        return bundle
    monkeypatch.setattr(scheduler, "fetch_stratospheric_forecast", fake_fetch)
    monkeypatch.setattr(
        scheduler, "persist_stratospheric_bundle",
        lambda value: {"persisted": False, "status": "PERSISTENCE_FAILED",
                       "error_type": "RuntimeError", "error_detail": "immutable_metadata_mismatch"},
    )
    monkeypatch.setattr(
        scheduler.continuous_store, "get",
        lambda *args, **kwargs: {"last_success_at": None},
    )
    captured = []
    monkeypatch.setattr(
        scheduler.continuous_store, "put",
        lambda source, payload, **kwargs: captured.append((source, payload, kwargs)),
    )
    result = asyncio.run(scheduler.ingest_noaa_gfs_stratosphere())
    assert result["status"] == "UNAVAILABLE"
    assert "immutable_metadata_mismatch" in captured[0][2]["extra"]["detail"]
    scheduler._state.pop("noaa_gfs_stratosphere_10hpa", None)
