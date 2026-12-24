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


@pytest.mark.integration
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="requires PostgreSQL integration database")
def test_provider_request_claim_is_atomic_and_preserves_last_success(monkeypatch):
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

    source = f"ci_cooldown_{uuid.uuid4().hex}"
    last_good = {"provider": "MET_NO", "forecast": [1, 2, 3]}
    try:
        continuous_store.put(
            source, last_good, status="ONLINE",
            source_url="https://example.invalid/metno",
            extra={"last_modified": "Wed, 24 Dec 2026 12:00:00 GMT"},
        )
        assert continuous_store.claim_request(
            source, interval_seconds=3 * 60 * 60 + 15 * 60,
            extra={"request_started_at": "2026-12-24T16:00:00+00:00"},
        ) is False

        with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
            connection.execute(
                "UPDATE continuous_feed_snapshots SET fetched_at = now() - interval '4 hours' WHERE source = %s",
                (source,),
            )

        assert continuous_store.claim_request(
            source, interval_seconds=3 * 60 * 60 + 15 * 60,
            extra={"request_started_at": "2026-12-24T16:00:00+00:00"},
        ) is True
        current = continuous_store.get(source)
        assert current is not None
        assert current["status"] == "REQUEST_STARTED"
        assert current["payload"] is None
        assert current["last_success_payload"] == last_good
        assert current["extra"]["last_modified"] == "Wed, 24 Dec 2026 12:00:00 GMT"
        assert current["extra"]["request_started_at"] == "2026-12-24T16:00:00+00:00"
        assert continuous_store.claim_request(
            source, interval_seconds=3 * 60 * 60 + 15 * 60,
        ) is False
    finally:
        with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
            connection.execute("DELETE FROM continuous_feed_snapshots WHERE source = %s", (source,))
