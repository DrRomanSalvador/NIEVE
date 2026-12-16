"""Durable continuous feed store for public/official sources.

Persisted on local disk (SQLite). No Redis and no external DB cluster required.
Workers on the same host share CONTINUOUS_STORE_PATH. Multi-host needs a shared
volume for that file, or each host runs an independent continuous feed.

Last-known-good payloads are retained when a refresh fails so the product can
serve DEGRADED real data instead of empty responses.
"""
from __future__ import annotations

import copy
import json
import os
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_lock = threading.RLock()
_memory: dict[str, dict[str, Any]] = {}

DEFAULT_DB_PATH = Path(
    os.getenv(
        "CONTINUOUS_STORE_PATH",
        str(Path(__file__).resolve().parents[2] / "data" / "continuous_feed.sqlite3"),
    )
)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _db_path() -> Path:
    path = Path(os.getenv("CONTINUOUS_STORE_PATH", str(DEFAULT_DB_PATH)))
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(_db_path()), timeout=30, isolation_level=None)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS feed_snapshots (
            source TEXT PRIMARY KEY,
            status TEXT NOT NULL,
            fetched_at TEXT NOT NULL,
            source_url TEXT,
            extra_json TEXT,
            payload_json TEXT,
            last_success_at TEXT,
            last_success_payload_json TEXT,
            last_success_status TEXT,
            updated_at TEXT NOT NULL
        )
        """
    )
    return conn


def _serialize(value: Any) -> str | None:
    if value is None:
        return None
    return json.dumps(value, ensure_ascii=False, default=str, separators=(",", ":"))


def _deserialize(raw: str | None) -> Any:
    if raw is None:
        return None
    return json.loads(raw)


def put(
    source: str,
    payload: Any,
    *,
    status: str,
    source_url: str | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Upsert a source snapshot. Successful payloads become last-known-good."""
    now = _now().isoformat()
    success_statuses = {"ONLINE", "DEGRADED", "NO_NEW_SCENE"}
    with _lock:
        previous = _memory.get(source) or {}
        last_success_at = previous.get("last_success_at")
        last_success_payload = previous.get("last_success_payload")
        last_success_status = previous.get("last_success_status")

        conn = _connect()
        try:
            row = conn.execute(
                "SELECT last_success_at, last_success_payload_json, last_success_status FROM feed_snapshots WHERE source = ?",
                (source,),
            ).fetchone()
            if row and row[1] and last_success_payload is None:
                last_success_at = row[0]
                last_success_payload = _deserialize(row[1])
                last_success_status = row[2]

            if status in success_statuses and payload is not None:
                last_success_at = now
                last_success_payload = copy.deepcopy(payload)
                last_success_status = status

            envelope = {
                "source": source,
                "status": status,
                "fetched_at": now,
                "source_url": source_url,
                "payload": copy.deepcopy(payload),
                "extra": copy.deepcopy(extra or {}),
                "last_success_at": last_success_at,
                "last_success_payload": copy.deepcopy(last_success_payload),
                "last_success_status": last_success_status,
            }
            _memory[source] = copy.deepcopy(envelope)

            conn.execute(
                """
                INSERT INTO feed_snapshots (
                    source, status, fetched_at, source_url, extra_json, payload_json,
                    last_success_at, last_success_payload_json, last_success_status, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(source) DO UPDATE SET
                    status = excluded.status,
                    fetched_at = excluded.fetched_at,
                    source_url = COALESCE(excluded.source_url, feed_snapshots.source_url),
                    extra_json = excluded.extra_json,
                    payload_json = excluded.payload_json,
                    last_success_at = COALESCE(excluded.last_success_at, feed_snapshots.last_success_at),
                    last_success_payload_json = COALESCE(excluded.last_success_payload_json, feed_snapshots.last_success_payload_json),
                    last_success_status = COALESCE(excluded.last_success_status, feed_snapshots.last_success_status),
                    updated_at = excluded.updated_at
                """,
                (
                    source,
                    status,
                    now,
                    source_url,
                    _serialize(extra or {}),
                    _serialize(payload),
                    last_success_at if status in success_statuses and payload is not None else None,
                    _serialize(last_success_payload) if status in success_statuses and payload is not None else None,
                    last_success_status if status in success_statuses and payload is not None else None,
                    now,
                ),
            )
        finally:
            conn.close()
    return copy.deepcopy(envelope)


def get(source: str, *, max_age_seconds: float | None = None,
        allow_last_success: bool = True) -> dict[str, Any] | None:
    """Return stored envelope. Optionally fall back to last-known-good payload."""
    with _lock:
        item = _memory.get(source)
        if item is None:
            conn = _connect()
            try:
                row = conn.execute(
                    """
                    SELECT source, status, fetched_at, source_url, extra_json, payload_json,
                           last_success_at, last_success_payload_json, last_success_status
                    FROM feed_snapshots WHERE source = ?
                    """,
                    (source,),
                ).fetchone()
            finally:
                conn.close()
            if row is None:
                return None
            item = {
                "source": row[0],
                "status": row[1],
                "fetched_at": row[2],
                "source_url": row[3],
                "extra": _deserialize(row[4]) or {},
                "payload": _deserialize(row[5]),
                "last_success_at": row[6],
                "last_success_payload": _deserialize(row[7]),
                "last_success_status": row[8],
            }
            _memory[source] = copy.deepcopy(item)
        item = copy.deepcopy(item)

    age = None
    try:
        fetched = datetime.fromisoformat(str(item["fetched_at"]).replace("Z", "+00:00"))
        age = max(0.0, (_now() - fetched).total_seconds())
    except Exception:
        age = None
    item["age_seconds"] = age
    fresh = (
        item.get("payload") is not None
        and item.get("status") in {"ONLINE", "DEGRADED", "NO_NEW_SCENE"}
        and (max_age_seconds is None or (age is not None and age <= max_age_seconds))
    )
    item["fresh"] = bool(fresh)

    if not fresh and allow_last_success and item.get("last_success_payload") is not None:
        item = {
            **item,
            "payload": copy.deepcopy(item["last_success_payload"]),
            "status": "DEGRADED_LAST_SUCCESS",
            "fresh": False,
            "served_last_success": True,
            "original_status": item.get("status"),
        }
        if item.get("last_success_at"):
            try:
                success_at = datetime.fromisoformat(str(item["last_success_at"]).replace("Z", "+00:00"))
                item["last_success_age_seconds"] = max(0.0, (_now() - success_at).total_seconds())
            except Exception:
                item["last_success_age_seconds"] = None
    return item


def snapshot() -> dict[str, Any]:
    with _lock:
        conn = _connect()
        try:
            rows = conn.execute(
                """
                SELECT source, status, fetched_at, source_url, extra_json,
                       last_success_at, last_success_status,
                       CASE WHEN payload_json IS NULL THEN 0 ELSE 1 END AS has_payload,
                       CASE WHEN last_success_payload_json IS NULL THEN 0 ELSE 1 END AS has_last_success
                FROM feed_snapshots
                ORDER BY source
                """
            ).fetchall()
        finally:
            conn.close()

    out: dict[str, Any] = {}
    now = _now()
    for row in rows:
        age = None
        try:
            fetched = datetime.fromisoformat(str(row[2]).replace("Z", "+00:00"))
            age = (now - fetched).total_seconds()
        except Exception:
            age = None
        out[row[0]] = {
            "source": row[0],
            "status": row[1],
            "fetched_at": row[2],
            "source_url": row[3],
            "age_seconds": age,
            "has_payload": bool(row[7]),
            "has_last_success": bool(row[8]),
            "last_success_at": row[5],
            "last_success_status": row[6],
            "extra": _deserialize(row[4]) or {},
            "backend": "sqlite_file",
            "path": str(_db_path()),
        }
    return out


def clear() -> None:
    with _lock:
        _memory.clear()
        conn = _connect()
        try:
            conn.execute("DELETE FROM feed_snapshots")
        finally:
            conn.close()
