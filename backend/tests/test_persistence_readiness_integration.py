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
