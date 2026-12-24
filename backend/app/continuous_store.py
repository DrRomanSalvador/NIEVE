"""PostgreSQL-backed durable store for continuous public-source snapshots.

No local SQLite or process-memory persistence is used. Each operation is committed
through DATABASE_URL; last-known-good payloads survive process restarts and deploys.
"""
from __future__ import annotations

import copy
import hmac
import json
import os
from datetime import datetime, timezone
from typing import Any

import psycopg
from psycopg.types.json import Jsonb


def _database_url() -> str:
    value = os.getenv("DATABASE_URL", "").strip()
    if value.startswith("postgres://"):
        value = "postgresql://" + value[len("postgres://"):]
    if not value:
        raise RuntimeError("DATABASE_URL is required for continuous PostgreSQL persistence")
    return value


def _connect():
    return psycopg.connect(_database_url(), connect_timeout=3)


def _ensure_schema(conn) -> None:
    """Verify the versioned schema exists; never apply DDL during application requests."""
    row = conn.execute(
        "SELECT to_regclass('public.continuous_feed_snapshots')"
    ).fetchone()
    if not row or row[0] is None:
        raise RuntimeError(
            "continuous_feed_snapshots_schema_missing; apply the versioned migration explicitly"
        )


def _iso(value):
    return value.isoformat() if value is not None else None


def _now():
    return datetime.now(timezone.utc)


def put(source: str, payload: Any, *, status: str, source_url: str | None = None,
        extra: dict[str, Any] | None = None) -> dict[str, Any]:
    now = _now()
    fresh_success = status in {"ONLINE", "DEGRADED", "NO_NEW_SCENE"} and payload is not None
    # A stale backfill is not current data, but a successfully acquired raster
    # is still a durable last-success snapshot. Require at least one asset.
    historical_success = (
        status in {"STALE_DATA", "STALE_DEGRADED"}
        and isinstance(payload, dict)
        and bool(payload.get("assets"))
    )
    success = fresh_success or historical_success
    with _connect() as conn:
        _ensure_schema(conn)
        row = conn.execute(
            "SELECT last_success_at, last_success_payload_json, last_success_status "
            "FROM continuous_feed_snapshots WHERE source = %s",
            (source,),
        ).fetchone()
        last_at, last_payload, last_status = row if row else (None, None, None)
        if success:
            last_at, last_payload, last_status = now, copy.deepcopy(payload), status
        conn.execute("""
            INSERT INTO continuous_feed_snapshots
                (source, status, fetched_at, source_url, extra_json, payload_json,
                 last_success_at, last_success_payload_json, last_success_status, updated_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (source) DO UPDATE SET
                status = EXCLUDED.status,
                fetched_at = EXCLUDED.fetched_at,
                source_url = COALESCE(EXCLUDED.source_url, continuous_feed_snapshots.source_url),
                extra_json = EXCLUDED.extra_json,
                payload_json = EXCLUDED.payload_json,
                last_success_at = EXCLUDED.last_success_at,
                last_success_payload_json = EXCLUDED.last_success_payload_json,
                last_success_status = EXCLUDED.last_success_status,
                updated_at = EXCLUDED.updated_at
        """, (
            source, status, now, source_url, Jsonb(extra or {}),
            Jsonb(copy.deepcopy(payload)) if payload is not None else None,
            last_at, Jsonb(copy.deepcopy(last_payload)) if last_payload is not None else None, last_status, now,
        ))
    return {"source": source, "status": status, "fetched_at": now.isoformat(),
            "last_success_at": _iso(last_at), "backend": "postgresql"}


def claim_request(source: str, *, interval_seconds: int,
                  source_url: str | None = None,
                  extra: dict[str, Any] | None = None) -> bool:
    """Atomically reserve a provider request interval across process restarts/instances."""
    if not isinstance(interval_seconds, int) or isinstance(interval_seconds, bool) or interval_seconds <= 0:
        raise ValueError("interval_seconds_must_be_positive_integer")
    now = _now()
    with _connect() as conn:
        _ensure_schema(conn)
        row = conn.execute("""
            INSERT INTO continuous_feed_snapshots
                (source, status, fetched_at, source_url, extra_json, payload_json,
                 last_success_at, last_success_payload_json, last_success_status, updated_at)
            VALUES (%s, 'REQUEST_STARTED', %s, %s, %s, NULL, NULL, NULL, NULL, %s)
            ON CONFLICT (source) DO UPDATE SET
                status = 'REQUEST_STARTED',
                fetched_at = EXCLUDED.fetched_at,
                source_url = COALESCE(EXCLUDED.source_url, continuous_feed_snapshots.source_url),
                extra_json = COALESCE(continuous_feed_snapshots.extra_json, '{}'::jsonb) || EXCLUDED.extra_json,
                payload_json = NULL,
                updated_at = EXCLUDED.updated_at
            WHERE continuous_feed_snapshots.fetched_at
                <= EXCLUDED.fetched_at - (%s * INTERVAL '1 second')
            RETURNING source
        """, (source, now, source_url, Jsonb(extra or {}), now, interval_seconds)).fetchone()
    return row is not None


def get(source: str, *, max_age_seconds: float | None = None,
        allow_last_success: bool = True) -> dict[str, Any] | None:
    with _connect() as conn:
        _ensure_schema(conn)
        row = conn.execute("""
            SELECT source, status, fetched_at, source_url, extra_json, payload_json,
                   last_success_at, last_success_payload_json, last_success_status
            FROM continuous_feed_snapshots WHERE source = %s
        """, (source,)).fetchone()
    if not row:
        return None
    fetched = row[2]
    age = max(0.0, (_now() - fetched).total_seconds())
    payload = row[5]
    status = row[1]
    if max_age_seconds is not None and age > max_age_seconds and allow_last_success and row[7] is not None:
        payload, status = row[7], "DEGRADED_LAST_SUCCESS"
    return {
        "source": row[0], "status": status, "fetched_at": _iso(fetched),
        "source_url": row[3], "extra": row[4] or {}, "payload": payload,
        "age_seconds": age, "last_success_at": _iso(row[6]),
        "last_success_payload": row[7], "last_success_status": row[8],
        "has_payload": payload is not None, "has_last_success": row[7] is not None,
        "backend": "postgresql",
    }


def snapshot() -> dict[str, Any]:
    with _connect() as conn:
        _ensure_schema(conn)
        rows = conn.execute("""
            SELECT source, status, fetched_at, source_url, extra_json, payload_json,
                   last_success_at, last_success_payload_json, last_success_status
            FROM continuous_feed_snapshots ORDER BY source
        """).fetchall()
    now = _now()
    result = {}
    for row in rows:
        age = max(0.0, (now - row[2]).total_seconds())
        result[row[0]] = {
            "source": row[0], "status": row[1], "fetched_at": _iso(row[2]),
            "source_url": row[3], "age_seconds": age, "extra": row[4] or {},
            "has_payload": row[5] is not None,
            "has_last_success": row[7] is not None,
            "last_success_at": _iso(row[6]), "last_success_status": row[8],
            "backend": "postgresql",
        }
    return result


def clear() -> None:
    with _connect() as conn:
        _ensure_schema(conn)
        conn.execute("DELETE FROM continuous_feed_snapshots")
