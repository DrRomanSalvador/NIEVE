"""Optional PostgreSQL persistence with bounded latency and memory fallback."""
from __future__ import annotations
import asyncio
import logging
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
import psycopg
from .engine import HORIZONS, MODEL_VERSION

logger = logging.getLogger("nivo.persistence")
_DATABASE_URL = os.getenv("DATABASE_URL")
_SCHEMA_PATH = Path(__file__).resolve().parents[2] / "database" / "init.sql"
_LOCK = asyncio.Lock()
_CONNECTION = None
_SCHEMA_READY = False
_STATE = "disabled" if not _DATABASE_URL else "waiting_for_postgis"
_RETRY_AFTER = 0.0
_RETRY_SECONDS = 20.0

def persistence_status() -> dict:
    return {"mode": _STATE, "enabled": bool(_DATABASE_URL), "schema_ready": _SCHEMA_READY}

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
    global _CONNECTION, _SCHEMA_READY, _STATE, _RETRY_AFTER
    if not _DATABASE_URL:
        _STATE = "disabled"
        return False
    if _SCHEMA_READY and _CONNECTION is not None and not _CONNECTION.closed:
        return True
    if time.monotonic() < _RETRY_AFTER:
        return False
    try:
        _CONNECTION = await psycopg.AsyncConnection.connect(
            _DATABASE_URL, connect_timeout=2, autocommit=True
        )
        cursor = await _CONNECTION.execute(
            "SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'postgis')"
        )
        row = await cursor.fetchone()
        if not row or not row[0]:
            await _close_connection()
            _STATE = "waiting_for_postgis"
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
        _STATE = "connected"
        _RETRY_AFTER = 0.0
        logger.info("persistence_ready schema=database/init.sql pistes_seeded=%s", len(PISTES))
        return True
    except Exception as exc:
        await _close_connection()
        _STATE = "unavailable"
        _RETRY_AFTER = time.monotonic() + _RETRY_SECONDS
        logger.warning("persistence_unavailable error=%s", type(exc).__name__)
        return False

async def persist_predictions(entries, mode: str) -> bool:
    """Persist a batch of model outputs; database errors never fail the API."""
    global _STATE, _RETRY_AFTER
    if not _DATABASE_URL:
        return False
    try:
        async with asyncio.timeout(1.8):
            async with _LOCK:
                if not await _initialize_locked():
                    return False
                now = datetime.now(timezone.utc)
                provider = "open_meteo" if mode == "open_meteo" else "synthetic_demo"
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
        _STATE = "connected"
        logger.info("persistence_write_ok run_id=%s piste_count=%s prediction_rows=%s",
                    run_id, len(entries), len(rows))
        return True
    except Exception as exc:
        _STATE = "unavailable"
        _RETRY_AFTER = time.monotonic() + _RETRY_SECONDS
        logger.warning("persistence_write_failed error=%s; serving_from_memory=true",
                       type(exc).__name__)
        await _close_connection()
        return False
