"""Readiness integration test against the isolated CI database only."""
import asyncio
import os

import psycopg
import pytest
import app.db as db

pytestmark = [pytest.mark.integration, pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="isolated CI DATABASE_URL required")]


def test_readiness_matches_real_postgres_extensions_and_schema():
    url = os.environ["DATABASE_URL"]
    with psycopg.connect(url) as conn:
        available = conn.execute(
            "SELECT EXISTS (SELECT 1 FROM pg_available_extensions WHERE name='postgis')"
        ).fetchone()[0]
        installed = conn.execute(
            "SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname='postgis')"
        ).fetchone()[0]
        required = {
            "resort", "piste", "forecast_run", "piste_prediction", "normalized_observation",
            "weather_snapshot", "weather_snapshot_hourly", "weather_snapshot_capture",
            "forecast_run_provenance", "nwp_forecast_run", "nwp_forecast_value",
        }
        present = {row[0] for row in conn.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname='public'"
        ).fetchall()}
    result = asyncio.run(db.persistence_readiness())
    if not available:
        assert result["status"] == "no_postgis_available"
    elif not installed or not required.issubset(present):
        assert result["status"] == "schema_missing"
    else:
        assert result["status"] == "ready"
    assert result["last_checked_at"]


def test_readiness_matches_ci_expected_state():
    expected = os.getenv("READINESS_EXPECTED_STATUS")
    if not expected:
        pytest.skip("READINESS_EXPECTED_STATUS not set for this CI stage")
    result = asyncio.run(db.persistence_readiness())
    assert result["status"] == expected, result



def _integration_snapshot_bundle():
    import hashlib
    import json
    import uuid
    from datetime import datetime, timedelta, timezone
    start = datetime(2026, 12, 13, tzinfo=timezone.utc)
    rows = []
    for index in range(336):
        rows.append({
            "time": (start + timedelta(hours=index)).isoformat(),
            "temperature_c": -2.0, "precip_mm": 0.0, "rain_mm": 0.0,
            "snowfall_cm": 0.0, "wind_kmh": 5.0, "radiation_wm2": 0.0,
        })
    coordinates = {"latitude": 42.77, "longitude": -0.36}
    canonical = json.dumps({"coordinates": coordinates, "hourly": rows},
                           sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    digest = hashlib.sha256(canonical).hexdigest()
    return {
        "data": rows,
        "metadata": {
            "coordinates": coordinates, "snapshot_sha256": digest, "snapshot_id": digest[:24],
            "capture_id": str(uuid.uuid4()), "provenance_status": "degraded",
            "source": "ci_fixture", "synthetic": True, "stale": False,
            "snapshot_at": start.isoformat(), "fetched_at": start.isoformat(),
        },
        "raw_payload_bytes": None,
    }


@pytest.mark.integration
def test_auto_init_false_empty_schema_prediction_requests_are_read_only(monkeypatch):
    """Use a real PostGIS database and a role whose default transactions are read-only."""
    from fastapi.testclient import TestClient
    import app.main as main_module
    readonly_url = os.getenv("READONLY_DATABASE_URL")
    if not os.getenv("AUTO_INIT_EMPTY_SCHEMA_TEST"):
        pytest.skip("AUTO_INIT_EMPTY_SCHEMA_TEST is configured only before schema creation in CI")
    if not readonly_url:
        pytest.skip("READONLY_DATABASE_URL is configured only by the isolated PostGIS CI job")
    db._DATABASE_URL = readonly_url
    db._PERSISTENCE_AUTO_INIT = False
    db._SCHEMA_READY = False
    db._CONNECTION = None
    db._RETRY_AFTER = 0.0
    db._READINESS_CACHE.clear()
    async def weather(*args, **kwargs):
        return _integration_snapshot_bundle()
    async def snow(*args, **kwargs):
        return {"status": "fixture", "data": []}
    def forbidden_simulation(*args, **kwargs):
        raise AssertionError("simulate() must not run while schema is missing")
    monkeypatch.setattr(main_module, "forecast_bundle", weather)
    monkeypatch.setattr(main_module, "_snow_report_safe", snow)
    monkeypatch.setattr(main_module, "simulate", forbidden_simulation)
    client = TestClient(main_module.app)
    for endpoint in (
        "/api/predictions?resort=formigal&mode=demo",
        "/api/alerts?resort=formigal&mode=demo",
    ):
        for _ in range(5):
            response = client.get(endpoint)
            assert response.status_code == 503, response.text
            assert response.json()["detail"] == "schema_missing; migración pendiente"

    # Exercise the prediction persistence entry point directly as well.
    assert asyncio.run(db.persist_predictions([], "demo", [])) is False

    with psycopg.connect(readonly_url) as conn:
        missing = conn.execute(
            "SELECT name FROM unnest(%s::text[]) AS name "
            "WHERE to_regclass('public.' || name) IS NULL ORDER BY name",
            (["weather_snapshot", "weather_snapshot_hourly", "weather_snapshot_capture", "forecast_run_provenance"],),
        ).fetchall()
    assert [row[0] for row in missing] == [
        "forecast_run_provenance", "weather_snapshot", "weather_snapshot_capture", "weather_snapshot_hourly"
    ]


@pytest.mark.integration
def test_auto_init_false_persists_when_schema_is_ready(monkeypatch):
    if not os.getenv("AUTO_INIT_READY_TEST"):
        pytest.skip("AUTO_INIT_READY_TEST is configured after init.sql in CI")
    db._DATABASE_URL = os.environ["DATABASE_URL"]
    db._PERSISTENCE_AUTO_INIT = False
    db._SCHEMA_READY = False
    db._CONNECTION = None
    db._RETRY_AFTER = 0.0
    db._READINESS_CACHE.clear()
    result = asyncio.run(db.persist_weather_snapshot(_integration_snapshot_bundle()))
    assert result["persistence_status"] == "persisted"
    assert db.persistence_status()["auto_init"] is False


@pytest.mark.integration
def test_auto_init_true_initializes_empty_postgis_database(monkeypatch, caplog):
    url = os.getenv("AUTO_INIT_TRUE_DATABASE_URL")
    if not url:
        pytest.skip("AUTO_INIT_TRUE_DATABASE_URL is configured only by the isolated PostGIS CI job")
    from pathlib import Path
    monkeypatch.setattr(db, "_SCHEMA_PATH", Path(__file__).resolve().parents[2] / "database" / "init.sql")
    monkeypatch.setattr(db, "_DATABASE_URL", url)
    monkeypatch.setattr(db, "_PERSISTENCE_AUTO_INIT", True)
    monkeypatch.setattr(db, "_SCHEMA_READY", False)
    monkeypatch.setattr(db, "_CONNECTION", None)
    monkeypatch.setattr(db, "_RETRY_AFTER", 0.0)
    monkeypatch.setattr(db, "_READINESS_CACHE", {})
    try:
        assert asyncio.run(db._initialize_locked()) is True
        assert "persistence_auto_init_executed" in caplog.text
        with psycopg.connect(url) as conn:
            tables = {row[0] for row in conn.execute(
                "SELECT tablename FROM pg_tables WHERE schemaname='public'"
            ).fetchall()}
            resorts = conn.execute("SELECT COUNT(*) FROM resort").fetchone()[0]
        assert set(db.REQUIRED_PERSISTENCE_TABLES).issubset(tables)
        assert resorts >= 2
    finally:
        if db._CONNECTION is not None:
            asyncio.run(db._close_connection())
