"""Optional PostgreSQL persistence with bounded latency and memory fallback."""
from __future__ import annotations

import asyncio
import hashlib
import json
import math
import logging
import os
from collections import OrderedDict
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb

from .engine import HORIZONS, MODEL_VERSION

logger = logging.getLogger("nivo.persistence")
_DATABASE_URL = os.getenv("DATABASE_URL")
_AUTO_INIT_RAW = os.getenv("PERSISTENCE_AUTO_INIT", "false").strip().lower()
if _AUTO_INIT_RAW not in ("1", "true", "yes", "on", "0", "false", "no", "off"):
    raise ValueError("PERSISTENCE_AUTO_INIT must be a boolean")
_PERSISTENCE_AUTO_INIT = _AUTO_INIT_RAW in ("1", "true", "yes", "on")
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

REQUIRED_PERSISTENCE_TABLES = (
    "resort", "piste", "forecast_run", "piste_prediction", "normalized_observation",
    "weather_snapshot", "weather_snapshot_hourly", "weather_snapshot_capture",
    "forecast_run_provenance", "nwp_forecast_run", "nwp_forecast_value",
)
_READINESS_CACHE_SECONDS = 15.0
_READINESS_CACHE = {}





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


async def persistence_readiness() -> dict:
    """Probe PostgreSQL/PostGIS readiness in a bounded read-only transaction."""
    checked_at = _utc_now()
    if not _DATABASE_URL:
        return {"status": "not_checked", "detail": "database_url_not_configured",
                "last_checked_at": checked_at, "missing_tables": [], "postgis_version": None}
    cache_key = _DATABASE_URL
    cached = _READINESS_CACHE.get(cache_key)
    now = time.monotonic()
    if cached and now - cached[0] < _READINESS_CACHE_SECONDS:
        return dict(cached[1])
    connection = None
    try:
        async with asyncio.timeout(2.5):
            connection = await psycopg.AsyncConnection.connect(
                _DATABASE_URL, connect_timeout=_CONNECT_TIMEOUT_SECONDS, autocommit=True,
            )
            await connection.execute("BEGIN READ ONLY")
            await connection.execute("SET LOCAL statement_timeout = '1000ms'")
            cursor = await connection.execute("SELECT 1")
            if (await cursor.fetchone()) != (1,):
                result = {"status": "connection_error", "detail": "select_1_failed",
                          "last_checked_at": checked_at, "missing_tables": [], "postgis_version": None}
            else:
                cursor = await connection.execute(
                    "SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname='postgis'), "
                    "EXISTS (SELECT 1 FROM pg_available_extensions WHERE name='postgis'), "
                    "(SELECT extversion FROM pg_extension WHERE extname='postgis')"
                )
                installed, available, version = await cursor.fetchone()
                if not available:
                    result = {"status": "no_postgis_available", "detail": "postgis_not_available_on_server",
                              "last_checked_at": checked_at, "missing_tables": [], "postgis_version": None}
                elif not installed:
                    result = {"status": "postgis_not_enabled", "detail": "postgis_extension_not_installed",
                              "last_checked_at": checked_at, "missing_tables": [], "postgis_version": None}
                else:
                    cursor = await connection.execute(
                        "SELECT name FROM unnest(%s::text[]) AS name "
                        "WHERE to_regclass('public.' || name) IS NULL ORDER BY name",
                        (list(REQUIRED_PERSISTENCE_TABLES),),
                    )
                    missing = [row[0] for row in await cursor.fetchall()]
                    if missing:
                        result = {"status": "schema_missing", "detail": "required_tables_missing",
                                  "last_checked_at": checked_at, "missing_tables": missing,
                                  "postgis_version": version}
                    else:
                        result = {"status": "ready", "detail": "postgres_postgis_schema_ready",
                                  "last_checked_at": checked_at, "missing_tables": [],
                                  "postgis_version": version}
    except Exception as exc:
        logger.warning("persistence_readiness_failed error=%s", type(exc).__name__)
        result = {"status": "connection_error", "detail": "database_probe_failed",
                  "last_checked_at": checked_at, "missing_tables": [], "postgis_version": None}
    finally:
        if connection is not None:
            try:
                await connection.rollback()
            except Exception:
                pass
            try:
                await connection.close()
            except Exception:
                pass
    _READINESS_CACHE[cache_key] = (time.monotonic(), result)
    return dict(result)



async def load_latest_aifs_single_values(*, max_age_hours: float = 15.0) -> dict | None:
    """Read the newest fresh, persisted AIFS Single run for the configured Formigal point."""
    if not _DATABASE_URL:
        return None
    if not math.isfinite(float(max_age_hours)) or not 0 < float(max_age_hours) <= 24:
        raise ValueError("aifs_max_age_hours_out_of_bounds")
    connection = None
    try:
        async with asyncio.timeout(_PERSISTENCE_TIMEOUT_SECONDS * 3):
            connection = await psycopg.AsyncConnection.connect(
                _DATABASE_URL, connect_timeout=_CONNECT_TIMEOUT_SECONDS, autocommit=True,
            )
            await connection.execute("BEGIN READ ONLY")
            await connection.execute("SET LOCAL statement_timeout = '1000ms'")
            cursor = await connection.execute(
                """SELECT to_regclass('public.nwp_forecast_run'),
                          to_regclass('public.nwp_forecast_value')"""
            )
            run_table, value_table = await cursor.fetchone()
            if run_table is None or value_table is None:
                return None
            cursor = await connection.execute(
                """SELECT id, run_issued_at, retrieved_at, raw_sha256, attribution, license_status
                   FROM public.nwp_forecast_run
                   WHERE source_id=%s AND model_id=%s AND stream=%s AND product_type=%s
                     AND run_issued_at >= NOW() - (%s * INTERVAL '1 hour')
                   ORDER BY run_issued_at DESC, retrieved_at DESC LIMIT 1""",
                ("ECMWF_OPEN_DATA", "aifs-single", "oper", "fc", float(max_age_hours)),
            )
            run = await cursor.fetchone()
            if run is None:
                return None
            run_id, issued, retrieved, digest, attribution, license_status = run
            cursor = await connection.execute(
                """SELECT member_id, parameter, step_start_hours, step_end_hours,
                          valid_at, value, units, grid_latitude, grid_longitude,
                          grid_distance_km, spatial_support, level_type
                   FROM public.nwp_forecast_value WHERE run_id=%s
                   ORDER BY parameter, step_end_hours""", (run_id,),
            )
            stored = await cursor.fetchall()
            values = [{
                "member_id": row[0], "parameter": row[1],
                "step_start_hours": int(row[2]), "step_end_hours": int(row[3]),
                "valid_at_utc": row[4].isoformat(), "value": float(row[5]),
                "units": row[6], "grid_latitude": float(row[7]),
                "grid_longitude": float(row[8]), "grid_distance_km": float(row[9]),
                "spatial_support": row[10], "level_type": row[11],
            } for row in stored]
            return {
                "run_id": int(run_id), "run_issued_at_utc": issued.isoformat(),
                "retrieved_at_utc": retrieved.isoformat(), "raw_sha256": digest,
                "attribution": attribution, "license_status": license_status,
                "values": values,
            }
    except Exception as exc:
        logger.warning("aifs_forecast_read_failed error=%s", type(exc).__name__)
        return None
    finally:
        if connection is not None:
            try:
                await connection.rollback()
            except Exception:
                pass
            try:
                await connection.close()
            except Exception:
                pass


async def nwp_persistence_status() -> dict:
    """Return read-only, database-backed status and row counts for ECMWF NWP."""
    checked_at = _utc_now()
    if not _DATABASE_URL:
        return {
            "status": "not_configured",
            "detail": "database_url_not_configured",
            "checked_at": checked_at,
            "runs_count": None,
            "values_count": None,
            "latest_run_issued_at": None,
            "latest_valid_at": None,
        }

    connection = None
    try:
        async with asyncio.timeout(2.5):
            connection = await psycopg.AsyncConnection.connect(
                _DATABASE_URL, connect_timeout=_CONNECT_TIMEOUT_SECONDS, autocommit=True,
            )
            await connection.execute("BEGIN READ ONLY")
            await connection.execute("SET LOCAL statement_timeout = '1000ms'")
            cursor = await connection.execute(
                "SELECT to_regclass('public.nwp_forecast_run'), "
                "to_regclass('public.nwp_forecast_value')"
            )
            run_table, value_table = await cursor.fetchone()
            if run_table is None or value_table is None:
                missing = [
                    name for name, present in (
                        ("nwp_forecast_run", run_table),
                        ("nwp_forecast_value", value_table),
                    ) if present is None
                ]
                return {
                    "status": "schema_missing",
                    "detail": "nwp_migration_not_applied",
                    "checked_at": checked_at,
                    "missing_tables": missing,
                    "runs_count": None,
                    "values_count": None,
                    "latest_run_issued_at": None,
                    "latest_valid_at": None,
                }

            cursor = await connection.execute(
                "SELECT COUNT(*)::bigint, MAX(run_issued_at) FROM public.nwp_forecast_run"
            )
            runs_count, latest_run = await cursor.fetchone()
            cursor = await connection.execute(
                "SELECT COUNT(*)::bigint, MAX(valid_at) FROM public.nwp_forecast_value"
            )
            values_count, latest_valid = await cursor.fetchone()
            return {
                "status": "ready" if runs_count and values_count else "schema_ready_no_data",
                "detail": "nwp_tables_present",
                "checked_at": checked_at,
                "missing_tables": [],
                "runs_count": int(runs_count),
                "values_count": int(values_count),
                "latest_run_issued_at": latest_run.isoformat() if latest_run else None,
                "latest_valid_at": latest_valid.isoformat() if latest_valid else None,
            }
    except Exception as exc:
        logger.warning("nwp_persistence_status_failed error=%s", type(exc).__name__)
        return {
            "status": "unavailable",
            "detail": "database_probe_failed",
            "error_type": type(exc).__name__,
            "checked_at": checked_at,
            "runs_count": None,
            "values_count": None,
            "latest_run_issued_at": None,
            "latest_valid_at": None,
        }
    finally:
        if connection is not None:
            try:
                await connection.rollback()
            except Exception:
                pass
            try:
                await connection.close()
            except Exception:
                pass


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
        "auto_init": _PERSISTENCE_AUTO_INIT,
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
    if not _PERSISTENCE_AUTO_INIT:
        # Inspect the existing schema only. This branch must never apply DDL or seed data.
        readiness = await persistence_readiness()
        if readiness.get("status") != "ready":
            _STATE = readiness.get("status", "schema_missing")
            _LAST_ERROR = "schema_missing; migración pendiente" if _STATE == "schema_missing" else readiness.get("detail")
            _LAST_CHECKED_AT = readiness.get("last_checked_at") or _utc_now()
            _SCHEMA_READY = False
            return False
        try:
            _CONNECTION = await psycopg.AsyncConnection.connect(
                _DATABASE_URL, connect_timeout=_CONNECT_TIMEOUT_SECONDS, autocommit=True,
            )
            _SCHEMA_READY = True
            _record_success()
            logger.info("persistence_existing_schema_connected auto_init=false")
            return True
        except Exception as exc:
            await _close_connection()
            _record_failure(exc, phase="existing_schema_connect")
            return False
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
        logger.warning("persistence_auto_init_executed auto_init=true operation=apply_schema_and_seed_catalog")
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
                 official_name=EXCLUDED.official_name, difficulty=EXCLUDED.difficulty""",
                [(p.id, p.resort, p.sector, p.name, p.difficulty) for p in PISTES],
            )
        # Idempotent spatial provenance and geometry-integrity guard.
        cursor = await _CONNECTION.execute(
            "SELECT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'piste_geom_valid_srid4326_ck')"
        )
        constraint_exists = (await cursor.fetchone())[0]
        if not constraint_exists:
            await _CONNECTION.execute(
                """ALTER TABLE piste ADD CONSTRAINT piste_geom_valid_srid4326_ck
                   CHECK (geom IS NULL OR (
                       ST_SRID(geom) = 4326
                       AND ST_GeometryType(geom) = 'ST_LineString'
                       AND ST_IsValid(geom)
                   )) NOT VALID"""
            )
        await _CONNECTION.execute("CREATE INDEX IF NOT EXISTS piste_geom_gix ON piste USING GIST (geom)")
        _SCHEMA_READY = True
        _record_success()
        logger.info("persistence_ready schema=database/init.sql pistes_seeded=%s", len(PISTES))
        return True
    except Exception as exc:
        await _close_connection()
        _record_failure(exc, phase="initialization")
        return False


def _parse_snapshot_timestamp(value, field):
    if not isinstance(value, str) or not value:
        raise ValueError(f"snapshot {field} is required")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError(f"snapshot {field} must be timezone-aware")
    return parsed.astimezone(timezone.utc)


def validate_weather_snapshot(bundle: dict) -> dict:
    """Validate the immutable 336-hour payload and recompute its unchanged canonical digest."""
    if not isinstance(bundle, dict) or not isinstance(bundle.get("data"), list):
        raise ValueError("weather snapshot bundle/data is invalid")
    rows = bundle["data"]
    if len(rows) != 336:
        raise ValueError("weather snapshot must contain exactly 336 hourly rows")
    metadata = bundle.get("metadata")
    if not isinstance(metadata, dict):
        raise ValueError("weather snapshot metadata is required")
    coordinates = metadata.get("coordinates")
    if not isinstance(coordinates, dict) or set(coordinates) != {"latitude", "longitude"}:
        raise ValueError("weather snapshot coordinates are invalid")
    canonical = json.dumps(
        {"coordinates": coordinates, "hourly": rows},
        sort_keys=True, separators=(",", ":"), ensure_ascii=False,
    ).encode("utf-8")
    digest = hashlib.sha256(canonical).hexdigest()
    if metadata.get("snapshot_sha256") != digest or metadata.get("snapshot_id") != digest[:24]:
        raise ValueError("weather snapshot canonical identity mismatch")
    provenance_status = metadata.get("provenance_status")
    if provenance_status not in ("valid", "degraded", "unavailable"):
        raise ValueError("weather snapshot provenance_status is invalid")
    if provenance_status == "valid" and (
        metadata.get("source") not in {"open_meteo", "open_meteo_public"}
        or metadata.get("synthetic") is True
        or metadata.get("stale") is True
    ):
        raise ValueError("valid provenance requires a fresh external Open-Meteo forecast")
    times = []
    numeric_fields = ("temperature_c", "precip_mm", "rain_mm", "snowfall_cm", "wind_kmh", "radiation_wm2")
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ValueError(f"weather snapshot row {index} is invalid")
        stamp = _parse_snapshot_timestamp(row.get("time"), f"hourly[{index}].time")
        if times and stamp - times[-1] != timedelta(hours=1):
            raise ValueError("weather snapshot hours must be unique, ordered and consecutive")
        for field in numeric_fields:
            value = row.get(field)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
                raise ValueError(f"weather snapshot {field} at hour {index} is invalid")
        times.append(stamp)
    capture_id = metadata.get("capture_id")
    try:
        from uuid import UUID
        UUID(str(capture_id))
    except (TypeError, ValueError, AttributeError) as exc:
        raise ValueError("weather snapshot capture_id must be a UUID") from exc
    raw_payload = bundle.get("raw_payload_bytes")
    synthetic = metadata.get("synthetic") is True
    payload = None
    payload_sha256 = None
    if synthetic:
        if raw_payload is not None:
            raise ValueError("synthetic snapshot must not carry an external source payload")
    else:
        if not isinstance(raw_payload, bytes) or not raw_payload:
            raise ValueError("external snapshot requires original source payload bytes")
        payload = json.loads(raw_payload.decode("utf-8"))
        payload_sha256 = hashlib.sha256(raw_payload).hexdigest()
    fetched_at = metadata.get("fetched_at")
    return {
        "rows": rows, "coordinates": coordinates, "digest": digest,
        "snapshot_id": digest[:24], "start_time": times[0], "end_time": times[-1],
        "metadata": metadata, "capture_id": str(capture_id),
        "fetched_at": _parse_snapshot_timestamp(fetched_at, "fetched_at") if fetched_at else None,
        "snapshot_at": _parse_snapshot_timestamp(metadata.get("snapshot_at"), "snapshot_at"),
        "raw_payload": payload, "raw_payload_bytes": raw_payload,
        "source_payload_sha256": payload_sha256,
    }


async def _persist_weather_snapshot_transaction(connection, snapshot: dict):
    """Persist one validated snapshot using the caller's PostgreSQL connection."""
    metadata = snapshot["metadata"]
    async with connection.transaction():
        await connection.execute(
            """INSERT INTO weather_snapshot
               (snapshot_sha256, snapshot_id, coordinates, hour_count, start_time, end_time)
               VALUES (%s, %s, %s, 336, %s, %s)
               ON CONFLICT DO NOTHING""",
            (snapshot["digest"], snapshot["snapshot_id"], Jsonb(snapshot["coordinates"]),
             snapshot["start_time"], snapshot["end_time"]),
        )
        async with connection.cursor() as cursor:
            await cursor.executemany(
                """INSERT INTO weather_snapshot_hourly
                   (snapshot_sha256, hour_index, valid_at, temperature_c, precip_mm,
                    rain_mm, snowfall_cm, wind_kmh, radiation_wm2)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                   ON CONFLICT (snapshot_sha256, hour_index) DO NOTHING""",
                [(snapshot["digest"], i, _parse_snapshot_timestamp(row["time"], f"hourly[{i}].time"),
                  float(row["temperature_c"]), float(row["precip_mm"]), float(row["rain_mm"]),
                  float(row["snowfall_cm"]), float(row["wind_kmh"]), float(row["radiation_wm2"]))
                 for i, row in enumerate(snapshot["rows"])],
            )
        cursor = await connection.execute(
            "SELECT COUNT(*) FROM weather_snapshot_hourly WHERE snapshot_sha256 = %s",
            (snapshot["digest"],),
        )
        hourly_count = int((await cursor.fetchone())[0])
        if hourly_count != 336:
            raise RuntimeError(f"weather snapshot hourly integrity failure: {hourly_count}/336")
        cursor = await connection.execute(
            """INSERT INTO weather_snapshot_capture
               (capture_id, snapshot_sha256, fetched_at, snapshot_at, source, data_type,
                provenance_status, stale, synthetic, served_from_cache, fallback_reason,
                source_payload, source_payload_bytes, source_payload_sha256)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
               RETURNING ingested_at""",
            (snapshot["capture_id"], snapshot["digest"], snapshot["fetched_at"],
             snapshot["snapshot_at"], str(metadata.get("source", "unknown")),
             str(metadata.get("data_type", "unknown")), metadata["provenance_status"],
             metadata.get("stale") is True, metadata.get("synthetic") is True,
             metadata.get("served_from_cache") is True, metadata.get("fallback_reason"),
             Jsonb(snapshot["raw_payload"]) if snapshot["raw_payload"] is not None else None,
             snapshot["raw_payload_bytes"], snapshot["source_payload_sha256"]),
        )
        return (await cursor.fetchone())[0]


async def persist_weather_snapshot(bundle: dict) -> dict:
    """Atomically persist content, all 336 hourly rows and its distinct capture event."""
    snapshot = validate_weather_snapshot(bundle)
    if not _DATABASE_URL:
        raise RuntimeError("weather snapshot persistence unavailable: DATABASE_URL not configured")
    metadata = snapshot["metadata"]
    try:
        async with asyncio.timeout(_PERSISTENCE_TIMEOUT_SECONDS):
            async with _LOCK:
                if not await _initialize_locked():
                    if not _PERSISTENCE_AUTO_INIT and _STATE == "schema_missing":
                        raise RuntimeError("schema_missing; migración pendiente")
                    raise RuntimeError("weather snapshot persistence unavailable: database not ready")
                ingested_at = await _persist_weather_snapshot_transaction(_CONNECTION, snapshot)
        _record_success()
        return {
            "snapshot_id": snapshot["snapshot_id"],
            "snapshot_sha256": snapshot["digest"],
            "capture_id": snapshot["capture_id"],
            "fetched_at": metadata.get("fetched_at"),
            "snapshot_at": metadata["snapshot_at"],
            "ingested_at": ingested_at.isoformat(),
            "provenance_status": metadata["provenance_status"],
            "persistence_status": "persisted",
        }
    except Exception as exc:
        _record_failure(exc, phase="weather_snapshot_write")
        await _close_connection()
        message = "schema_missing; migración pendiente" if "schema_missing" in str(exc) else "weather snapshot persistence failed; simulation was not started"
        raise RuntimeError(message) from exc


def _has_observed_piste_initial_state(piste, result) -> bool:
    """Return true only for predictions initialized from a traceable, piste-scoped observation."""
    if not isinstance(result, dict):
        return False
    if result.get("initial_swe_status") != "derived_from_piste_specific_depth_range":
        return False
    observation = result.get("initial_snow_observation")
    if not isinstance(observation, dict):
        return False
    return all((
        observation.get("spatial_scope") == "individual_piste",
        observation.get("piste_id") == getattr(piste, "id", None),
        bool(str(observation.get("source") or "").strip()),
        bool(str(observation.get("source_record_id") or "").strip()),
        bool(str(observation.get("observed_at") or "").strip()),
    ))


async def persist_predictions(
    entries,
    mode: str,
    observations=None,
    *,
    weather_snapshot_sha256: str | None = None,
    provider: str | None = None,
) -> bool:
    """Persist forecasts with their immutable weather snapshot and normalized source records."""
    observations = observations or []
    # Never create forecast_run/piste_prediction history from synthetic snowpack
    # priors or from observations that cannot be traced to this exact piste.
    if not entries or not all(
        _has_observed_piste_initial_state(piste, result)
        for piste, result in entries
    ):
        await persist_normalized_observations(observations)
        logger.info(
            "prediction_persistence_skipped reason=initial_snow_state_not_traceable "
            "entry_count=%s",
            len(entries),
        )
        return False
    if weather_snapshot_sha256 is not None and (
        not isinstance(weather_snapshot_sha256, str)
        or len(weather_snapshot_sha256) != 64
        or any(char not in "0123456789abcdef" for char in weather_snapshot_sha256)
    ):
        _record_failure(ValueError("invalid_weather_snapshot_sha256"), phase="write")
        return False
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
                resolved_provider = str(provider or "").strip()[:120] or (
                    "open_meteo"
                    if any(item.get("source_family") == "open_meteo" for item in observations)
                    else "synthetic_demo"
                )
                async with _CONNECTION.transaction():
                    cursor = await _CONNECTION.execute(
                        "INSERT INTO forecast_run (provider, model_version, mode) VALUES (%s, %s, %s) RETURNING id",
                        (resolved_provider, MODEL_VERSION, mode),
                    )
                    run_id = (await cursor.fetchone())[0]
                    await _CONNECTION.execute(
                        """INSERT INTO forecast_run_provenance
                           (run_id, weather_snapshot_sha256) VALUES (%s, %s)""",
                        (run_id, weather_snapshot_sha256),
                    )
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



async def persist_normalized_observations(observations) -> dict:
    """Persist source records independently of forecast-run creation; idempotent by source key."""
    items = list(observations or [])
    if not items:
        return {"persisted": True, "attempted": 0}
    _buffer_observations(items)
    pending = list(_MEMORY_OBSERVATIONS.values())[:_MEMORY_FLUSH_BATCH]
    if not _DATABASE_URL:
        _record_failure(RuntimeError("DATABASE_URL not configured"), phase="observation_disabled")
        return {"persisted": False, "attempted": len(items)}
    try:
        async with asyncio.timeout(_PERSISTENCE_TIMEOUT_SECONDS):
            async with _LOCK:
                if not await _initialize_locked():
                    return {"persisted": False, "attempted": len(items), "inserted": 0}
                async with _CONNECTION.cursor() as cursor:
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
                        ) for item in pending],
                    )
        for item in pending:
            _MEMORY_OBSERVATIONS.pop(_observation_key(item), None)
        _record_success()
        return {"persisted": True, "attempted": len(pending)}
    except Exception as exc:
        _buffer_observations(items)
        _record_failure(exc, phase="normalized_observation_write")
        await _close_connection()
        return {"persisted": False, "attempted": len(items),
                "error_type": type(exc).__name__}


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



async def get_piste_geospatial(piste_ids=None) -> dict:
    """Read only verified/declared geospatial fields; never expose legacy altitude proxies."""
    if not _DATABASE_URL:
        return {}
    try:
        async with asyncio.timeout(1.0):
            async with _LOCK:
                if not await _initialize_locked():
                    return {}
                if piste_ids is None:
                    cursor = await _CONNECTION.execute(
                        """SELECT id, cota_max_m, cota_min_m,
                                  COALESCE(length_m, CASE WHEN geom IS NULL THEN NULL ELSE ST_Length(geom::geography) END),
                                  elevation_source,
                                  COALESCE(length_source, CASE WHEN geom IS NULL THEN NULL ELSE 'derived_from_postgis_geography' END),
                                  geometry_source,
                                  elevation_status,
                                  COALESCE(length_status, CASE WHEN geom IS NULL THEN 'unverified_proxy' ELSE 'partial' END),
                                  geometry_status,
                                  CASE WHEN geom IS NULL THEN NULL ELSE ST_AsGeoJSON(geom)::jsonb END,
                                  CASE WHEN geom IS NULL THEN NULL ELSE ST_IsValid(geom) END,
                                  CASE WHEN geom IS NULL THEN NULL ELSE ST_GeometryType(geom) END,
                                  CASE WHEN geom IS NULL THEN 0 ELSE ST_NPoints(geom) END,
                                  CASE WHEN geom IS NULL THEN NULL ELSE ST_Length(geom::geography) END
                           FROM piste ORDER BY id"""
                    )
                else:
                    cursor = await _CONNECTION.execute(
                        """SELECT id, cota_max_m, cota_min_m,
                                  COALESCE(length_m, CASE WHEN geom IS NULL THEN NULL ELSE ST_Length(geom::geography) END),
                                  elevation_source,
                                  COALESCE(length_source, CASE WHEN geom IS NULL THEN NULL ELSE 'derived_from_postgis_geography' END),
                                  geometry_source,
                                  elevation_status,
                                  COALESCE(length_status, CASE WHEN geom IS NULL THEN 'unverified_proxy' ELSE 'partial' END),
                                  geometry_status,
                                  CASE WHEN geom IS NULL THEN NULL ELSE ST_AsGeoJSON(geom)::jsonb END,
                                  CASE WHEN geom IS NULL THEN NULL ELSE ST_IsValid(geom) END,
                                  CASE WHEN geom IS NULL THEN NULL ELSE ST_GeometryType(geom) END,
                                  CASE WHEN geom IS NULL THEN 0 ELSE ST_NPoints(geom) END,
                                  CASE WHEN geom IS NULL THEN NULL ELSE ST_Length(geom::geography) END
                           FROM piste WHERE id = ANY(%s) ORDER BY id""",
                        (piste_ids,),
                    )
                rows = await cursor.fetchall()
        _record_success()
        result = {}
        for row in rows:
            result[row[0]] = {
                "cota_max_m": row[1], "cota_min_m": row[2], "length_m": row[3],
                "elevation_source": row[4], "length_source": row[5],
                "geometry_source": row[6], "elevation_status": row[7],
                "length_status": row[8], "geometry_status": row[9],
                "geometry_geojson": row[10], "geometry_is_valid": row[11],
                "geometry_type": row[12], "geometry_points": int(row[13] or 0),
                "geometry_length_m": float(row[14]) if row[14] is not None else None,
            }
        return result
    except Exception as exc:
        _record_failure(exc, phase="geospatial_read")
        await _close_connection()
        return {}


async def geospatial_integrity_status() -> dict:
    """Bounded PostGIS audit; returns unavailable instead of breaking public API."""
    if not _DATABASE_URL:
        return {"available": False, "reason": "database_disabled"}
    try:
        async with asyncio.timeout(1.2):
            async with _LOCK:
                if not await _initialize_locked():
                    return {"available": False, "reason": "database_degraded"}
                cursor = await _CONNECTION.execute(
                    """SELECT
                         COUNT(*) AS piste_count,
                         COUNT(*) FILTER (WHERE geom IS NOT NULL) AS geometry_count,
                         COUNT(*) FILTER (WHERE geom IS NOT NULL AND ST_IsValid(geom)) AS valid_geometry_count,
                         COUNT(*) FILTER (WHERE geom IS NOT NULL AND NOT ST_IsValid(geom)) AS invalid_geometry_count,
                         COUNT(*) FILTER (WHERE cota_max_m IS NOT NULL AND cota_min_m IS NOT NULL) AS elevation_count,
                         COUNT(*) FILTER (WHERE length_m IS NOT NULL) AS length_count,
                         COUNT(*) FILTER (WHERE geom IS NOT NULL AND ST_SRID(geom) = 4326
                             AND ST_GeometryType(geom) = 'ST_LineString') AS linestring_4326_count,
                         COUNT(*) FILTER (WHERE geom IS NOT NULL AND ST_NPoints(geom) >= 2) AS geometry_with_points
                       FROM piste"""
                )
                row = await cursor.fetchone()
                idx = await _CONNECTION.execute(
                    """SELECT EXISTS (
                         SELECT 1
                         FROM pg_index i
                         JOIN pg_class idx ON idx.oid = i.indexrelid
                         JOIN pg_class tbl ON tbl.oid = i.indrelid
                         JOIN pg_namespace ns ON ns.oid = tbl.relnamespace
                         JOIN pg_am am ON am.oid = idx.relam
                         WHERE ns.nspname='public' AND tbl.relname='piste'
                           AND idx.relname='piste_geom_gix'
                           AND am.amname='gist' AND i.indisvalid
                       )"""
                )
                index_ok = (await idx.fetchone())[0]
        _record_success()
        return {
            "available": True, "piste_count": int(row[0]),
            "geometry_count": int(row[1]), "valid_geometry_count": int(row[2]),
            "invalid_geometry_count": int(row[3]), "elevation_count": int(row[4]),
            "length_count": int(row[5]), "linestring_4326_count": int(row[6]),
            "geometry_with_points": int(row[7]), "gist_index_valid": bool(index_ok),
            "persistence": persistence_status(),
        }
    except Exception as exc:
        _record_failure(exc, phase="geospatial_audit")
        await _close_connection()
        return {"available": False, "reason": type(exc).__name__, "persistence": persistence_status()}

async def latest_weather_capture_comparison(latitude: float | None = None, longitude: float | None = None) -> dict:
    """Read the two latest persisted capture events without initializing or writing."""
    if _CONNECTION is None or not _SCHEMA_READY:
        return {"status": "unavailable", "reason": "persistence_not_ready"}
    try:
        async with _LOCK:
            async with _CONNECTION.transaction():
                await _CONNECTION.execute("SET TRANSACTION READ ONLY")
                where_clause = ""
                parameters = ()
                if latitude is not None and longitude is not None:
                    where_clause = "WHERE s.coordinates = %s"
                    parameters = (Jsonb({
                        "latitude": round(float(latitude), 4),
                        "longitude": round(float(longitude), 4),
                    }),)
                cursor = await _CONNECTION.execute(
                    f"""SELECT c.capture_id::text, c.snapshot_sha256, c.fetched_at,
                               c.snapshot_at, c.ingested_at, c.source,
                               c.provenance_status, c.stale, c.synthetic,
                               s.hour_count, s.start_time, s.end_time,
                               COUNT(h.hour_index), AVG(h.temperature_c),
                               SUM(h.precip_mm), SUM(h.rain_mm), SUM(h.snowfall_cm)
                        FROM weather_snapshot_capture c
                        JOIN weather_snapshot s ON s.snapshot_sha256 = c.snapshot_sha256
                        LEFT JOIN weather_snapshot_hourly h
                          ON h.snapshot_sha256 = s.snapshot_sha256
                        {where_clause}
                        GROUP BY c.capture_id, c.snapshot_sha256, s.snapshot_sha256, s.hour_count,
                                 s.start_time, s.end_time
                        ORDER BY c.ingested_at DESC
                        LIMIT 2""",
                    parameters,
                )
                rows = await cursor.fetchall()
        captures = []
        for row in rows:
            captures.append({
                "capture_id": row[0],
                "snapshot_sha256": row[1].strip() if isinstance(row[1], str) else row[1],
                "fetched_at": row[2].isoformat() if row[2] else None,
                "snapshot_at": row[3].isoformat() if row[3] else None,
                "ingested_at": row[4].isoformat() if row[4] else None,
                "source": row[5], "provenance_status": row[6],
                "stale": row[7], "synthetic": row[8],
                "hour_count": row[9],
                "hourly_rows_found": row[12],
                "temperature_mean_c": float(row[13]) if row[13] is not None else None,
                "precipitation_total_mm": float(row[14]) if row[14] is not None else None,
                "rain_total_mm": float(row[15]) if row[15] is not None else None,
                "snowfall_total_cm": float(row[16]) if row[16] is not None else None,
            })
        if len(captures) < 2:
            return {"status": "insufficient_history", "captures": captures}
        current, previous = captures
        deltas = {}
        for key in ("temperature_mean_c", "precipitation_total_mm", "rain_total_mm", "snowfall_total_cm"):
            a, b = current[key], previous[key]
            deltas[key] = None if a is None or b is None else a - b
        return {"status": "available", "current": current, "previous": previous, "deltas": deltas}
    except Exception as exc:
        logger.warning("capture_comparison_read_failed error=%s", type(exc).__name__)
        return {"status": "unavailable", "reason": type(exc).__name__}


async def persist_nwp_forecast_bundle(bundle: dict) -> dict:
    """Append an immutable, idempotent ECMWF NWP run and its gridpoint values."""
    from .ecmwf_open_data import validate_ecmwf_bundle

    validate_ecmwf_bundle(bundle)
    if not _DATABASE_URL:
        return {"persisted": False, "status": "DATABASE_DISABLED", "runs": 0, "values": 0}
    try:
        async with asyncio.timeout(_PERSISTENCE_TIMEOUT_SECONDS * 3):
            async with _LOCK:
                if not await _initialize_locked():
                    return {"persisted": False, "status": "DATABASE_NOT_READY", "runs": 0, "values": 0}
                cursor = await _CONNECTION.execute(
                    "SELECT to_regclass('public.nwp_forecast_run'), to_regclass('public.nwp_forecast_value')"
                )
                run_table, value_table = await cursor.fetchone()
                if run_table is None or value_table is None:
                    return {"persisted": False, "status": "NWP_SCHEMA_MISSING", "runs": 0, "values": 0}
                persisted_runs = []
                total_values = 0
                async with _CONNECTION.transaction():
                    for run in bundle["runs"]:
                        issued = _parse_snapshot_timestamp(run["run_issued_at_utc"], "run_issued_at_utc")
                        retrieved = _parse_snapshot_timestamp(run["retrieved_at_utc"], "retrieved_at_utc")
                        cursor = await _CONNECTION.execute(
                            """INSERT INTO nwp_forecast_run
                               (source_id, model_id, model_family, stream, product_type,
                                dependence_group, transport_mirror, run_issued_at, retrieved_at,
                                grid_resolution_degrees, source_url, raw_sha256,
                                raw_bytes, license_status, attribution)
                               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                               ON CONFLICT (source_id, model_id, stream, product_type,
                                            run_issued_at, raw_sha256) DO NOTHING
                               RETURNING id""",
                            (run["source_id"], run["model_id"], run["model_family"],
                             run["stream"], run["product_type"], run.get("dependence_group"),
                             run["transport_mirror"], issued, retrieved, float(run["grid_resolution_degrees"]),
                             run["source_url"], run["raw_sha256"], int(run["raw_bytes"]),
                             run["license_status"], run["attribution"]),
                        )
                        row = await cursor.fetchone()
                        if row is None:
                            cursor = await _CONNECTION.execute(
                                """SELECT id, model_family, dependence_group,
                                          grid_resolution_degrees, source_url,
                                          raw_bytes, license_status, attribution
                                   FROM nwp_forecast_run
                                   WHERE source_id=%s AND model_id=%s AND stream=%s
                                     AND product_type=%s AND run_issued_at=%s AND raw_sha256=%s""",
                                (run["source_id"], run["model_id"], run["stream"],
                                 run["product_type"], issued, run["raw_sha256"]),
                            )
                            row = await cursor.fetchone()
                            # Retrieval time and transport mirror describe the first
                            # successful capture; identical source bytes remain idempotent
                            # when a later retry uses another mirror or timestamp.
                            expected_run_metadata = (
                                run["model_family"], run.get("dependence_group"),
                                float(run["grid_resolution_degrees"]), run["source_url"],
                                int(run["raw_bytes"]), run["license_status"], run["attribution"],
                            )
                            if row is not None and tuple(row[1:]) != expected_run_metadata:
                                raise RuntimeError("nwp_forecast_run_immutable_metadata_mismatch")
                        if row is None:
                            raise RuntimeError("nwp_forecast_run_idempotency_lookup_failed")
                        run_id = int(row[0])
                        values = run["values"]
                        async with _CONNECTION.cursor() as cursor:
                            await cursor.executemany(
                                """INSERT INTO nwp_forecast_value
                                   (run_id, member_id, parameter, step_start_hours,
                                    step_end_hours, step_range, valid_at, value, units,
                                    grid_latitude, grid_longitude, grid_distance_km,
                                    spatial_support, level_type)
                                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                                   ON CONFLICT (run_id, member_id, parameter,
                                                step_start_hours, step_end_hours) DO NOTHING""",
                                [(run_id, item["member_id"], item["parameter"],
                                  int(item["step_start_hours"]), int(item["step_end_hours"]),
                                  item.get("step_range"),
                                  _parse_snapshot_timestamp(item["valid_at_utc"], "valid_at_utc"),
                                  float(item["value"]), item["units"],
                                  float(item["grid_latitude"]), float(item["grid_longitude"]),
                                  float(item["grid_distance_km"]), item["spatial_support"],
                                  item.get("level_type", "unknown")) for item in values],
                            )
                        cursor = await _CONNECTION.execute(
                            """SELECT member_id, parameter, step_start_hours, step_end_hours,
                                      step_range, valid_at, value, units, grid_latitude,
                                      grid_longitude, grid_distance_km, spatial_support, level_type
                               FROM nwp_forecast_value
                               WHERE run_id=%s
                               ORDER BY member_id, parameter, step_start_hours, step_end_hours""",
                            (run_id,),
                        )
                        stored_rows = await cursor.fetchall()
                        expected_rows = sorted(
                            [(
                                str(item["member_id"]), str(item["parameter"]),
                                int(item["step_start_hours"]), int(item["step_end_hours"]),
                                item.get("step_range"),
                                _parse_snapshot_timestamp(item["valid_at_utc"], "valid_at_utc"),
                                float(item["value"]), str(item["units"]),
                                float(item["grid_latitude"]), float(item["grid_longitude"]),
                                float(item["grid_distance_km"]), str(item["spatial_support"]),
                                item.get("level_type", "unknown"),
                            ) for item in values],
                            key=lambda item: (item[0], item[1], item[2], item[3]),
                        )
                        if len(stored_rows) != len(expected_rows) or any(
                            tuple(stored) != expected
                            for stored, expected in zip(stored_rows, expected_rows)
                        ):
                            raise RuntimeError("nwp_forecast_value_immutable_content_mismatch")
                        stored_count = len(stored_rows)
                        persisted_runs.append({"run_id": run_id, "model_id": run["model_id"],
                                               "stream": run["stream"], "values": stored_count})
                        total_values += stored_count
        _record_success()
        return {"persisted": True, "status": "PERSISTED",
                "runs": len(persisted_runs), "values": total_values,
                "model_runs": persisted_runs}
    except Exception as exc:
        _record_failure(exc, phase="nwp_forecast_write")
        await _close_connection()
        return {"persisted": False, "status": "PERSISTENCE_FAILED",
                "error_type": type(exc).__name__, "runs": 0, "values": 0}


async def load_prediction_history(
    resort: str,
    *,
    start_date: date | None = None,
    end_date: date | None = None,
    limit: int = 100,
    offset: int = 0,
) -> dict:
    """Read persisted predictions and their exact weather-capture provenance."""
    if resort not in {"formigal", "panticosa"}:
        return {"status": "INVALID", "reason": "unknown_resort", "items": []}
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 500:
        return {"status": "INVALID", "reason": "limit_out_of_range", "items": []}
    if not isinstance(offset, int) or isinstance(offset, bool) or not 0 <= offset <= 1_000_000:
        return {"status": "INVALID", "reason": "offset_out_of_range", "items": []}
    if start_date is not None and end_date is not None and start_date > end_date:
        return {"status": "INVALID", "reason": "date_range_inverted", "items": []}
    if not _DATABASE_URL:
        return {"status": "UNAVAILABLE", "reason": "database_url_not_configured", "items": []}

    start_at = datetime.combine(start_date, datetime.min.time(), tzinfo=timezone.utc) if start_date else None
    end_at = datetime.combine(end_date + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc) if end_date else None
    filters = ["pi.resort_id = %s"]
    parameters: list = [resort]
    if start_at is not None:
        filters.append("pp.valid_at >= %s")
        parameters.append(start_at)
    if end_at is not None:
        filters.append("pp.valid_at < %s")
        parameters.append(end_at)
    where_sql = " AND ".join(filters)
    connection = None
    try:
        async with asyncio.timeout(_PERSISTENCE_TIMEOUT_SECONDS * 3):
            connection = await psycopg.AsyncConnection.connect(
                _DATABASE_URL, connect_timeout=_CONNECT_TIMEOUT_SECONDS, autocommit=True,
            )
            await connection.execute("BEGIN READ ONLY")
            await connection.execute("SET LOCAL statement_timeout = '2500ms'")
            cursor = await connection.execute(
                """SELECT to_regclass('public.forecast_run'),
                          to_regclass('public.piste_prediction'),
                          to_regclass('public.piste'),
                          to_regclass('public.weather_snapshot'),
                          to_regclass('public.weather_snapshot_capture'),
                          to_regclass('public.forecast_run_provenance')"""
            )
            if any(value is None for value in await cursor.fetchone()):
                return {"status": "UNAVAILABLE", "reason": "prediction_history_schema_missing", "items": []}
            cursor = await connection.execute(
                f"""SELECT COUNT(*)
                    FROM public.piste_prediction pp
                    JOIN public.piste pi ON pi.id = pp.piste_id
                    JOIN public.forecast_run fr ON fr.id = pp.run_id
                    WHERE {where_sql}""",
                tuple(parameters),
            )
            total = int((await cursor.fetchone())[0])
            cursor = await connection.execute(
                f"""SELECT pp.id, pp.run_id, pi.id, pi.official_name, pi.sector,
                           pp.valid_at, pp.horizon_hours, pp.swe_p10, pp.swe_p50, pp.swe_p90,
                           pp.continuity_probability, pp.ros_risk_index, pp.operational_status,
                           fr.created_at, fr.provider, fr.model_version, fr.mode,
                           frp.weather_snapshot_sha256, ws.snapshot_id,
                           capture.fetched_at, capture.source, capture.provenance_status
                    FROM public.piste_prediction pp
                    JOIN public.piste pi ON pi.id = pp.piste_id
                    JOIN public.forecast_run fr ON fr.id = pp.run_id
                    LEFT JOIN public.forecast_run_provenance frp ON frp.run_id = fr.id
                    LEFT JOIN public.weather_snapshot ws
                      ON ws.snapshot_sha256 = frp.weather_snapshot_sha256
                    LEFT JOIN LATERAL (
                        SELECT fetched_at, source, provenance_status
                        FROM public.weather_snapshot_capture
                        WHERE snapshot_sha256 = frp.weather_snapshot_sha256
                        ORDER BY ingested_at DESC, capture_id DESC
                        LIMIT 1
                    ) capture ON TRUE
                    WHERE {where_sql}
                    ORDER BY fr.created_at DESC, pp.valid_at DESC, pi.id, pp.horizon_hours
                    LIMIT %s OFFSET %s""",
                tuple(parameters + [limit, offset]),
            )
            rows = await cursor.fetchall()
            items = []
            for row in rows:
                digest = row[17].strip() if row[17] else None
                items.append({
                    "prediction_id": int(row[0]), "run_id": int(row[1]),
                    "resort": resort, "piste_id": row[2], "piste": row[3], "sector": row[4],
                    "valid_at": row[5].isoformat(), "horizon_hours": int(row[6]),
                    "swe_mm": {
                        "p10": float(row[7]) if row[7] is not None else None,
                        "p50": float(row[8]) if row[8] is not None else None,
                        "p90": float(row[9]) if row[9] is not None else None,
                    },
                    "continuity_probability": float(row[10]) if row[10] is not None else None,
                    "ros_risk_index": float(row[11]) if row[11] is not None else None,
                    "operational_status": row[12], "run_created_at": row[13].isoformat(),
                    "provider": row[14], "model_version": row[15], "mode": row[16],
                    "weather_snapshot": ({
                        "sha256": digest,
                        "snapshot_id": row[18].strip() if row[18] else None,
                        "fetched_at": row[19].isoformat() if row[19] else None,
                        "source": row[20], "provenance_status": row[21],
                    } if digest else None),
                })
            return {
                "status": "OK", "resort": resort, "items": items,
                "pagination": {
                    "total": total, "limit": limit, "offset": offset,
                    "has_more": offset + len(items) < total,
                },
                "date_filter_utc": {
                    "from": start_at.isoformat() if start_at else None,
                    "to_exclusive": end_at.isoformat() if end_at else None,
                },
            }
    except Exception as exc:
        logger.warning("prediction_history_read_failed error=%s", type(exc).__name__)
        return {"status": "UNAVAILABLE", "reason": "prediction_history_query_failed",
                "error_type": type(exc).__name__, "items": []}
    finally:
        if connection is not None:
            try:
                await connection.rollback()
            except Exception:
                pass
            try:
                await connection.close()
            except Exception:
                pass
