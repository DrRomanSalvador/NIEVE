import os
import uuid
from pathlib import Path

import psycopg

import pytest

from app import continuous_store


@pytest.mark.integration
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="requires PostgreSQL integration database")
def test_continuous_store_persists_last_known_good_in_postgres(monkeypatch):
    migration = (
        Path(__file__).resolve().parents[2]
        / "database"
        / "migrations"
        / "20261217_001_continuous_feed_snapshots.sql"
    )
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        for statement in migration.read_text(encoding="utf-8").split(";"):
            if statement.strip():
                connection.execute(statement)

    source = f"ci_test_{uuid.uuid4().hex}"
    first = {"depth_cm": 42, "provider": "fixture"}
    continuous_store.put(source, first, status="ONLINE", source_url="https://example.invalid/feed")
    continuous_store.put(source, None, status="UNAVAILABLE", extra={"reason": "provider_timeout"})

    current = continuous_store.get(source)
    assert current is not None
    assert current["backend"] == "postgresql"
    assert current["status"] == "UNAVAILABLE"
    assert current["has_last_success"] is True
    assert current["last_success_payload"] == first

    stale = continuous_store.get(source, max_age_seconds=0, allow_last_success=True)
    assert stale is not None
    assert stale["status"] == "DEGRADED_LAST_SUCCESS"
    assert stale["payload"] == first
