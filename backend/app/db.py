"""Optional PostgreSQL persistence with bounded latency and memory fallback."""
from __future__ import annotations

import asyncio
import logging
import os
from collections import OrderedDict
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb

from .engine import HORIZONS, MODEL_VERSION

logger = logging.getLogger("nivo.persistence")
_DATABASE_URL = os.getenv("DATABASE_URL")
_SCHEMA_PATH = Path(__file__).resolve().parents[1] / "database" / "init.sql"
_LOCK = asyncio.Lock()
_CONNECTION = None
_SCHEMA_READY = False
_STATE = "disabled" if not _DATABASE_URL else "waiting_for_postgis"
_LAST_ERROR = None if _DATABASE_URL else "DATABASE_URL not configured"
_LAST_CHECKED_AT = None
_RETRY_AFTER = 0.0
_RETRY_SECONDS = 20.0
_PERSISTENCE_TIMEOUT_SECONDS = 1.8
_CONNECT_TIMEOUT_SECONDS = 1.0
_MEMORY_OBSERVATIONS = OrderedDict()
_MEMORY_OBSERVATIONS_MAX = 5000
_MEMORY_FLUSH_BATCH = 2000




def _observation_key(item):
    return (item["source_family"], item["source_id"], item["source_record_id"])


def _buffer_observations(items) -> None:
    for item in items or []:
        key = _observation_key(item)
        _MEMORY_OBSERVATIONS[key] = item
        _MEMORY_OBSERVATIONS.move_to_end(key)
    while len(_MEMORY_OBSERVATIONS) > _MEMORY_OBSERVATIONS_MAX:
        _MEMORY_OBSERVATIONS.popitem(last=False)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _record_failure(exc: Exception, *, phase: str = "database") -> None:
    global _STATE, _LAST_ERROR, _LAST_CHECKED_AT, _RETRY_AFTER
    detail = str(exc).strip()
    if _DATABASE_URL:
        detail = detail.replace(_DATABASE_URL, "[redacted]")
    if len(detail) > 240:
        detail = detail[:237] + "..."
    _LAST_ERROR = f"{type(exc).__name__}: {detail}" if detail else type(exc).__name__
    _LAST_CHECKED_AT = _utc_now()
    _STATE = "unavailable"
    _RETRY_AFTER = time.monotonic() + _RETRY_SECONDS
    logger.warning("persistence_%s_failed error=%s", phase, type(exc).__name__)


def _record_success() -> None:
    global _STATE, _LAST_ERROR, _LAST_CHECKED_AT, _RETRY_AFTER
    _STATE = "connected"
    _LAST_ERROR = None
    _LAST_CHECKED_AT = _utc_now()
    _RETRY_AFTER = 0.0


def persistence_status() -> dict:
    connected = (
        _STATE == "connected"
        and _SCHEMA_READY
        and _CONNECTION is not None
        and not _CONNECTION.closed
    )
    return {
        "state": "connected" if connected else "degraded",
        "mode": _STATE,
        "enabled": bool(_DATABASE_URL),
        "schema_ready": _SCHEMA_READY,
        "last_error": _LAST_ERROR,
        "last_checked_at": _LAST_CHECKED_AT,
        "memory_observation_count": len(_MEMORY_OBSERVATIONS),
    }


async def _close_connection():
    global _CONNECTION, _SCHEMA_READY
    connection, _CONNECTION = _CONNECTION, None
    _SCHEMA_READY = False
    if connection is not None:
        try:
            await connection.close()
        except Exception:
            pass


async def _initialize_locked() -> bool:
    global _CONNECTION, _SCHEMA_READY, _STATE, _RETRY_AFTER, _LAST_ERROR, _LAST_CHECKED_AT
    if not _DATABASE_URL:
        _STATE = "disabled"
        _LAST_ERROR = "DATABASE_URL not configured"
        _LAST_CHECKED_AT = _utc_now()
        return False
    if _SCHEMA_READY and _CONNECTION is not None and not _CONNECTION.closed:
        _record_success()
        return True
    if time.monotonic() < _RETRY_AFTER:
        return False
    try:
        _CONNECTION = await psycopg.AsyncConnection.connect(
            _DATABASE_URL, connect_timeout=_CONNECT_TIMEOUT_SECONDS, autocommit=True,
        )
        cursor = await _CONNECTION.execute(
            "SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'postgis')"
        )
        row = await cursor.fetchone()
        if not row or not row[0]:
            await _close_connection()
            _STATE = "waiting_for_postgis"
            _LAST_ERROR = "PostGIS extension not installed"
            _LAST_CHECKED_AT = _utc_now()
            _RETRY_AFTER = time.monotonic() + _RETRY_SECONDS
            logger.warning("persistence_waiting reason=postgis_extension_not_installed")
            return False
        schema = _SCHEMA_PATH.read_text(encoding="utf-8")
        schema = "\n".join(
            line for line in schema.splitlines()
            if not line.lstrip().startswith("--")
            and "create extension if not exists postgis" not in line.lower()
        )
        for statement in (part.strip() for part in schema.split(";")):
            if statement:
                await _CONNECTION.execute(statement, prepare=False)
        await _CONNECTION.execute(
            """INSERT INTO resort (id, name)
               VALUES ('formigal', 'Formigal'), ('panticosa', 'Panticosa')
               ON CONFLICT (id) DO NOTHING"""
        )
        from .catalog import PISTES
        async with _CONNECTION.cursor() as cursor:
            await cursor.executemany(
                """INSERT INTO piste
               (id, resort_id, sector, official_name, difficulty,
                upper_m, lower_m, length_m, geometry_source, geom)
               VALUES (%s, %s, %s, %s, %s, NULL, NULL, NULL, 'not_available', NULL)
               ON CONFLICT (id) DO UPDATE SET
                 resort_id=EXCLUDED.resort_id, sector=EXCLUDED.sector,
                 official_name=EXCLUDED.official_name, difficulty=EXCLUDED.difficulty,
                 geometry_source='not_available', geom=NULL""",
                [(p.id, p.resort, p.sector, p.name, p.difficulty) for p in PISTES],
            )
        _SCHEMA_READY = True
        _record_success()
        logger.info("persistence_ready schema=database/init.sql pistes_seeded=%s", len(PISTES))
        return True
    except Exception as exc:
        await _close_connection()
        _record_failure(exc, phase="initialization")
        return False


async def persist_predictions(entries, mode: str, observations=None) -> bool:
    """Persist forecasts and normalized source records in one bounded DB operation."""
    observations = observations or []
    if not _DATABASE_URL:
        _buffer_observations(observations)
        _record_failure(RuntimeError("DATABASE_URL not configured"), phase="disabled")
        return False
    _buffer_observations(observations)
    pending_observations = list(_MEMORY_OBSERVATIONS.values())[:_MEMORY_FLUSH_BATCH]
    try:
        async with asyncio.timeout(_PERSISTENCE_TIMEOUT_SECONDS):
            async with _LOCK:
                if not await _initialize_locked():
                    _buffer_observations(observations)
                    return False
                now = datetime.now(timezone.utc)
                provider = (
                    "open_meteo"
                    if any(item.get("source_family") == "open_meteo" for item in observations)
                    else "synthetic_demo"
                )
                cursor = await _CONNECTION.execute(
                    "INSERT INTO forecast_run (provider, model_version, mode) VALUES (%s, %s, %s) RETURNING id",
                    (provider, MODEL_VERSION, mode),
                )
                run_id = (await cursor.fetchone())[0]
                rows = []
                for piste, result in entries:
                    for horizon, hours in HORIZONS.items():
                        values = result["horizons"][horizon]
                        swe = values["swe_mm"]
                        rows.append((
                            run_id, piste.id, now + timedelta(hours=hours), hours,
                            swe["p10"], swe["p50"], swe["p90"],
                            values["physical_continuity_probability"],
                            values["ros_risk_probability"], "unknown",
                        ))
                async with _CONNECTION.cursor() as cursor:
                    await cursor.executemany(
                        """INSERT INTO piste_prediction
                       (run_id, piste_id, valid_at, horizon_hours, swe_p10, swe_p50,
                        swe_p90, continuity_probability, ros_risk_index, operational_status)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                        rows,
                    )
                    if pending_observations:
                        await cursor.executemany(
                            """INSERT INTO normalized_observation
                           (source_family, source_id, source_record_id, resort_id,
                            variable, value, unit, observed_at, valid_at, quality_flag,
                            license_or_terms, payload_sha256)
                           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                           ON CONFLICT (source_family, source_id, source_record_id) DO NOTHING""",
                            [(
                                item["source_family"], item["source_id"], item["source_record_id"],
                                item["resort"], item["variable"], Jsonb(item["value"]), item["unit"],
                                item["observed_at"], item.get("valid_at"), item["quality_flag"],
                                item["license_or_terms"], item["payload_sha256"],
                            ) for item in pending_observations],
                        )
        for item in pending_observations:
            _MEMORY_OBSERVATIONS.pop(_observation_key(item), None)
        _record_success()
        logger.info(
            "persistence_write_ok run_id=%s piste_count=%s prediction_rows=%s normalized_observation_attempted=%s",
            run_id, len(entries), len(rows), len(pending_observations),
        )
        return True
    except Exception as exc:
        _buffer_observations(observations)
        _record_failure(exc, phase="write")
        await _close_connection()
        return False



async def normalized_observation_status() -> dict:
    """Return bounded read-only counts from normalized_observation."""
    if not _DATABASE_URL:
        return {
            "available": False, "total": None, "by_source_and_variable": [],
            "memory_fallback_count": len(_MEMORY_OBSERVATIONS),
            "persistence": persistence_status(),
        }
    try:
        async with asyncio.timeout(1.0):
            async with _LOCK:
                if not await _initialize_locked():
                    return {
                        "available": False, "total": None, "by_source_and_variable": [],
                        "memory_fallback_count": len(_MEMORY_OBSERVATIONS),
                        "persistence": persistence_status(),
                    }
                cursor = await _CONNECTION.execute(
                    """SELECT source_family, variable, COUNT(*)
                       FROM normalized_observation
                       GROUP BY source_family, variable
                       ORDER BY source_family, variable"""
                )
                rows = await cursor.fetchall()
        _record_success()
        grouped = [
            {"source_family": row[0], "variable": row[1], "count": int(row[2])}
            for row in rows
        ]
        return {
            "available": True,
            "total": sum(item["count"] for item in grouped),
            "memory_fallback_count": len(_MEMORY_OBSERVATIONS),
            "by_source_and_variable": grouped,
            "persistence": persistence_status(),
        }
    except Exception as exc:
        _record_failure(exc, phase="observation_status")
        await _close_connection()
        return {
            "available": False, "total": None, "by_source_and_variable": [],
            "memory_fallback_count": len(_MEMORY_OBSERVATIONS),
            "persistence": persistence_status(),
        }
