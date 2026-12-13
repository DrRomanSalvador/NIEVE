"""Real PostgreSQL integration tests for immutable weather snapshots.

Run with DATABASE_URL pointing to an isolated PostgreSQL 16 database.
These tests never target Railway production.
"""
import asyncio
import hashlib
import json
import os
import uuid
from datetime import datetime, timedelta, timezone

import psycopg
import pytest
from psycopg import AsyncConnection
from fastapi.testclient import TestClient

import app.db as db
import app.main as main_module
from app.weather import _attach_snapshot

pytestmark = pytest.mark.integration
DATABASE_URL = os.getenv("DATABASE_URL")


def _bundle():
    start = datetime(2026, 12, 1, tzinfo=timezone.utc)
    rows = [{
        "time": (start + timedelta(hours=i)).isoformat(),
        "temperature_c": -2.0, "precip_mm": 0.1, "rain_mm": 0.0,
        "snowfall_cm": 0.2, "wind_kmh": 8.0, "radiation_wm2": 10.0,
    } for i in range(336)]
    raw = json.dumps({"hourly": {"time": ["source"]}}).encode()
    return _attach_snapshot({
        "data": rows,
        "metadata": {
            "source": "open_meteo", "data_type": "forecast",
            "fetched_at": "2026-12-01T00:00:00+00:00",
            "stale": False, "synthetic": False, "served_from_cache": False,
        },
        "raw_payload_bytes": raw,
    }, 42.77, -0.36)


@pytest.fixture
def postgres():
    if not DATABASE_URL:
        pytest.skip("DATABASE_URL is required for isolated PostgreSQL integration tests")
    with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
        conn.execute("DROP TABLE IF EXISTS weather_snapshot_capture CASCADE")
        conn.execute("DROP TABLE IF EXISTS weather_snapshot_hourly CASCADE")
        conn.execute("DROP TABLE IF EXISTS weather_snapshot CASCADE")
        conn.execute("""
            CREATE TABLE weather_snapshot (
                snapshot_sha256 char(64) PRIMARY KEY CHECK (snapshot_sha256 ~ '^[0-9a-f]{64}$'),
                snapshot_id char(24) NOT NULL UNIQUE CHECK (snapshot_id ~ '^[0-9a-f]{24}$'),
                coordinates jsonb NOT NULL,
                hour_count integer NOT NULL CHECK (hour_count = 336),
                start_time timestamptz NOT NULL,
                end_time timestamptz NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE weather_snapshot_hourly (
                snapshot_sha256 char(64) NOT NULL REFERENCES weather_snapshot(snapshot_sha256) ON DELETE RESTRICT,
                hour_index smallint NOT NULL CHECK (hour_index BETWEEN 0 AND 335),
                valid_at timestamptz NOT NULL,
                temperature_c double precision NOT NULL,
                precip_mm double precision NOT NULL,
                rain_mm double precision NOT NULL,
                snowfall_cm double precision NOT NULL,
                wind_kmh double precision NOT NULL,
                radiation_wm2 double precision NOT NULL,
                PRIMARY KEY (snapshot_sha256, hour_index),
                UNIQUE (snapshot_sha256, valid_at)
            )
        """)
        conn.execute("""
            CREATE TABLE weather_snapshot_capture (
                capture_id uuid PRIMARY KEY,
                snapshot_sha256 char(64) NOT NULL REFERENCES weather_snapshot(snapshot_sha256) ON DELETE RESTRICT,
                fetched_at timestamptz,
                snapshot_at timestamptz NOT NULL,
                ingested_at timestamptz NOT NULL DEFAULT now(),
                source text NOT NULL,
                data_type text NOT NULL,
                provenance_status text NOT NULL CHECK (provenance_status IN ('valid','degraded','unavailable')),
                stale boolean NOT NULL,
                synthetic boolean NOT NULL,
                served_from_cache boolean NOT NULL,
                fallback_reason text,
                source_payload jsonb,
                source_payload_bytes bytea,
                source_payload_sha256 char(64),
                CHECK ((synthetic AND source_payload IS NULL AND source_payload_bytes IS NULL AND source_payload_sha256 IS NULL)
                    OR (NOT synthetic AND source_payload IS NOT NULL AND source_payload_bytes IS NOT NULL AND source_payload_sha256 IS NOT NULL))
            )
        """)
        yield conn


def _counts(conn, digest):
    snapshot = conn.execute("SELECT count(*) FROM weather_snapshot WHERE snapshot_sha256=%s", (digest,)).fetchone()[0]
    hourly = conn.execute("SELECT count(*) FROM weather_snapshot_hourly WHERE snapshot_sha256=%s", (digest,)).fetchone()[0]
    captures = conn.execute("SELECT count(*) FROM weather_snapshot_capture WHERE snapshot_sha256=%s", (digest,)).fetchone()[0]
    orphans = conn.execute("""
        SELECT count(*) FROM weather_snapshot_hourly h
        LEFT JOIN weather_snapshot s USING (snapshot_sha256)
        WHERE s.snapshot_sha256 IS NULL
    """).fetchone()[0]
    orphan_captures = conn.execute("""
        SELECT count(*) FROM weather_snapshot_capture c
        LEFT JOIN weather_snapshot s USING (snapshot_sha256)
        WHERE s.snapshot_sha256 IS NULL
    """).fetchone()[0]
    return snapshot, hourly, captures, orphans, orphan_captures


def _patch_connection(monkeypatch, async_connection):
    async def initialized():
        return True
    monkeypatch.setattr(db, "_DATABASE_URL", DATABASE_URL)
    monkeypatch.setattr(db, "_CONNECTION", async_connection)
    monkeypatch.setattr(db, "_SCHEMA_READY", True)
    monkeypatch.setattr(db, "_LOCK", asyncio.Lock())
    monkeypatch.setattr(db, "_initialize_locked", initialized)


def test_postgres_atomic_insert_persists_exactly_336_rows(postgres, monkeypatch):
    bundle = _bundle()
    conn = asyncio.run(AsyncConnection.connect(DATABASE_URL))
    _patch_connection(monkeypatch, conn)
    try:
        result = asyncio.run(db.persist_weather_snapshot(bundle))
        assert result["snapshot_sha256"] == bundle["metadata"]["snapshot_sha256"]
        assert result["snapshot_id"] == bundle["metadata"]["snapshot_id"]
        assert _counts(postgres, result["snapshot_sha256"]) == (1, 336, 1, 0, 0)
    finally:
        asyncio.run(conn.close())


def test_postgres_mid_batch_failure_rolls_back_without_orphans(postgres, monkeypatch):
    postgres.execute("""
        CREATE FUNCTION fail_at_hour_168() RETURNS trigger LANGUAGE plpgsql
        AS 'BEGIN
            IF NEW.hour_index = 168 THEN RAISE EXCEPTION ''injected CI-only failure''; END IF;
            RETURN NEW;
        END;';
    """)
    postgres.execute("""
        CREATE TRIGGER fail_at_hour_168 BEFORE INSERT ON weather_snapshot_hourly
        FOR EACH ROW EXECUTE FUNCTION fail_at_hour_168()
    """)
    bundle = _bundle()
    digest = bundle["metadata"]["snapshot_sha256"]
    conn = asyncio.run(AsyncConnection.connect(DATABASE_URL))
    _patch_connection(monkeypatch, conn)
    try:
        with pytest.raises(RuntimeError, match="simulation was not started"):
            asyncio.run(db.persist_weather_snapshot(bundle))
    finally:
        if not conn.closed:
            asyncio.run(conn.close())
    assert _counts(postgres, digest) == (0, 0, 0, 0, 0)


def test_postgres_concurrent_independent_connections_deduplicate_snapshot(postgres):
    first, second = _bundle(), _bundle()
    assert first["metadata"]["snapshot_sha256"] == second["metadata"]["snapshot_sha256"]
    assert first["metadata"]["capture_id"] != second["metadata"]["capture_id"]
    a = db.validate_weather_snapshot(first)
    b = db.validate_weather_snapshot(second)

    async def run():
        c1 = await AsyncConnection.connect(DATABASE_URL)
        c2 = await AsyncConnection.connect(DATABASE_URL)
        try:
            return await asyncio.gather(
                db._persist_weather_snapshot_transaction(c1, a),
                db._persist_weather_snapshot_transaction(c2, b),
            )
        finally:
            await c1.close()
            await c2.close()

    asyncio.run(run())
    assert _counts(postgres, first["metadata"]["snapshot_sha256"]) == (1, 336, 2, 0, 0)


def test_postgres_idempotent_content_reinsert_preserves_hourly_count(postgres, monkeypatch):
    first, second = _bundle(), _bundle()
    assert first["metadata"]["snapshot_sha256"] == second["metadata"]["snapshot_sha256"]
    conn = asyncio.run(AsyncConnection.connect(DATABASE_URL))
    _patch_connection(monkeypatch, conn)
    try:
        async def persist_twice():
            await db.persist_weather_snapshot(first)
            await db.persist_weather_snapshot(second)
        asyncio.run(persist_twice())
        assert _counts(postgres, first["metadata"]["snapshot_sha256"]) == (1, 336, 2, 0, 0)
    finally:
        if not conn.closed:
            asyncio.run(conn.close())


def test_integration_api_returns_503_before_simulation_when_snapshot_persistence_fails(monkeypatch):
    async def forecast(*args):
        return _bundle()

    async def persistence_failure(bundle):
        raise RuntimeError("CI integration persistence failure")

    called = {"simulate": False}

    async def simulation(*args, **kwargs):
        called["simulate"] = True
        return {}

    monkeypatch.setattr(main_module, "forecast_bundle", forecast)
    monkeypatch.setattr(main_module, "persist_weather_snapshot", persistence_failure)
    monkeypatch.setattr(main_module, "_result", simulation)
    response = TestClient(main_module.app).get(
        "/api/predictions?resort=formigal&mode=open_meteo"
    )
    assert response.status_code == 503
    assert called["simulate"] is False


def test_api_health_route_is_available():
    response = TestClient(main_module.app).get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
