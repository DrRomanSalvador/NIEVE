import os
import re
import asyncio
import csv
import io
import contextvars
import hashlib
import json
import logging
import math
import threading
import time
import uuid
from pathlib import Path
from collections import OrderedDict

from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, Response
from datetime import date, datetime, timedelta, timezone

from .catalog import PISTES, PISTES_CATALOG_METADATA
from .weather import forecast_bundle
from .engine import simulate, HORIZONS, MODEL_VERSION
from .snow_observations import fetch_aramon_report, sector_observation, ARAMON_URL
from .db import (persist_predictions, persist_weather_snapshot, persistence_status, persistence_readiness, normalized_observation_status, load_latest_aifs_single_values,
                 get_piste_geospatial, geospatial_integrity_status, latest_weather_capture_comparison, load_prediction_history)
from .ingestion import build_normalized_observations
from .ecmwf_aifs_weather import build_aifs_hourly_weather
from .source_evidence import load_source_evidence
from .phase5_validation import router as phase5_validation_router
from .operations_planning import router as operations_planning_router
from .geospatial_pipeline import router as geospatial_pipeline_router
from .openskidata import router as openskidata_router
from .downscale import build_piste_forcing
from .public_sources import load_public_source_catalog, public_source_summary
from .aemet_mountain import fetch_aemet_mountain_bulletin
from .aragon_avalanche import router as aragon_avalanche_router
from .aemet_alerts import router as aemet_alerts_router
from .aemet_open_data import fetch_aemet_station_inventory, fetch_aemet_daily_climatology, validate_daily_query
from .erhin_field_campaigns import load_erhin_field_campaigns, erhin_field_campaign_summary
from .saih_snow_stations import load_saih_snow_stations, saih_snow_station_summary
from .saih_telenivometers import fetch_saih_telenivometers
from .public_dem import fetch_cnig_mdt05
from .aramon_public_history import fetch_aramon_public_historical_report
from .icearagon_wfs import fetch_icearagon_ski_stations, discover_icearagon_wfs_feature_types
from .icearagon_services import fetch_icearagon_official_services
from .mapa_nieve_archive import discover_mapa_nieve_archive
from .mapa_erhin_basin_historicals import fetch_erhin_basin_historical_series
from .miteco_erhin_gis import fetch_miteco_erhin_wms_layers, fetch_miteco_erhin_gis_inventory, join_erhin_field_campaigns_to_gis
from .miteco_erhin_reports import fetch_miteco_erhin_ebro_weekly_reports, discover_miteco_erhin_legacy_archive, fetch_miteco_erhin_legacy_historicals
from .miteco_erhin_book import fetch_miteco_erhin_book_historicals
from .miteco_erhin_national_vafn import get_miteco_erhin_national_vafn_snapshots
from .che_erhin_weekly import che_erhin_weekly_summary
from .erhin_historical_api import historical_coverage as erhin_historical_coverage
from .saih_historical_summaries import saih_telenivometer_historical_summary
from .clms_hr_wsi import search_clms_hr_wsi_catalogue, discover_clms_csv_catalogue_files, validate_clms_query, validate_clms_product_types
from .public_sentinel2 import fetch_public_sentinel2_snow_cover
from .aemet_station_observations import fetch_aemet_station_observations, STATIONS as AEMET_STATIONS
from .clms_raster_ingestion import (
    router as clms_raster_ingestion_router,
    start_clms_raster_scheduler,
    stop_clms_raster_scheduler,
)

BRAND_CONFIG_CANDIDATES = (
    Path(__file__).resolve().parents[2] / "config" / "brand.yaml",
    Path(__file__).resolve().parents[1] / "config" / "brand.yaml",
)
BRAND_CONFIG_PATH = next((path for path in BRAND_CONFIG_CANDIDATES if path.is_file()), BRAND_CONFIG_CANDIDATES[0])


def _load_brand_name():
    try:
        for line in BRAND_CONFIG_PATH.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("name:"):
                value = line.split(":", 1)[1].strip().strip("\\\"' ")
                if value:
                    return value
    except OSError:
        pass
    raise RuntimeError("config/brand.yaml is required and must define name")


BRAND_NAME = _load_brand_name()
from .ingestion_scheduler import router as ingestion_scheduler_router, start_scheduler, stop_scheduler
from .mvp_production_routes import router as mvp_production_router

app = FastAPI(
    title=f"{BRAND_NAME} API",
    version=MODEL_VERSION,
    description="Experimental physical snow-continuity and rain-on-snow ensemble estimates.",
)
app.include_router(phase5_validation_router)
app.include_router(operations_planning_router)
if os.getenv("ENABLE_GEOPROCESSING_API", "false").lower() in {"1", "true", "yes", "on"}:
    app.include_router(geospatial_pipeline_router)
    app.include_router(openskidata_router)
app.include_router(ingestion_scheduler_router)
app.include_router(clms_raster_ingestion_router)
app.include_router(aragon_avalanche_router)
app.include_router(aemet_alerts_router)
app.include_router(mvp_production_router)


@app.on_event('startup')
async def _start_official_ingestion_scheduler():
    await start_scheduler()
    await start_clms_raster_scheduler()


@app.on_event('shutdown')
async def _stop_official_ingestion_scheduler():
    await stop_scheduler()
    await stop_clms_raster_scheduler()
MODE = os.getenv("DATA_MODE", "demo")
BUILD_SHA = os.getenv("RAILWAY_GIT_COMMIT_SHA") or os.getenv("GIT_COMMIT_SHA") or "NO_VERIFICADO"
FRONTEND_DIR = os.getenv("FRONTEND_DIR", os.path.abspath(os.path.join(os.path.dirname(__file__), "../../frontend")))
RESORTS = {
    "formigal": (42.7625, -0.3927778),
    "panticosa": (42.7044444, -0.2752778),
}
INFONIEVE_HISTORY_URL = "https://www.infonieve.es/estacion-esqui/formigal-panticosa/historico-nieve/"

logger = logging.getLogger("nivo.performance")
_REQUEST_TIMINGS = contextvars.ContextVar("request_timings", default=None)
_TIMING_LOCK = threading.Lock()
_RESULT_CACHE = OrderedDict()
_RESULT_LOCKS = {}
_RESULT_TTL_SECONDS = 300
_RESULT_CACHE_MAX = 256
_SIMULATION_SEMAPHORE = asyncio.Semaphore(2)
_WEATHER_CYCLE_CACHE = OrderedDict()
_WEATHER_CYCLE_LOCKS = {}
_WEATHER_CYCLE_TTL_SECONDS = 60
_WEATHER_CYCLE_CACHE_MAX = 256


def _record_timing(name, value):
    timings = _REQUEST_TIMINGS.get()
    if timings is not None:
        with _TIMING_LOCK:
            timings[name] = timings.get(name, 0.0) + float(value)


def _simulate_cached(piste, weather, members, snow_observation):
    relevant_weather = [
        {key: row.get(key) for key in ("temperature_c", "precip_mm", "rain_mm", "snowfall_cm", "radiation_wm2")}
        for row in weather
    ]
    payload = {
        "piste": piste.id, "weather": relevant_weather, "members": members,
        "snow_observation": snow_observation, "model_version": MODEL_VERSION,
    }
    key = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()
    with _TIMING_LOCK:
        lock = _RESULT_LOCKS.setdefault(key, threading.Lock())
    with lock:
        now = time.monotonic()
        with _TIMING_LOCK:
            cached = _RESULT_CACHE.get(key)
            if cached and now < cached[0]:
                _RESULT_CACHE.move_to_end(key)
                return cached[1], True
        result = simulate(piste, weather, members, initial_snow_observation=snow_observation)
        with _TIMING_LOCK:
            _RESULT_CACHE[key] = (time.monotonic() + _RESULT_TTL_SECONDS, result)
            _RESULT_CACHE.move_to_end(key)
            while len(_RESULT_CACHE) > _RESULT_CACHE_MAX:
                _RESULT_CACHE.popitem(last=False)
        return result, False


@app.middleware("http")
async def process_time_middleware(request, call_next):
    timings = {}
    token = _REQUEST_TIMINGS.set(timings)
    started = time.perf_counter()
    try:
        response = await call_next(request)
        total_ms = (time.perf_counter() - started) * 1000
        response.headers["X-Process-Time-Ms"] = f"{total_ms:.2f}"
        server_timing = [f"total;dur={total_ms:.2f}"]
        server_timing.extend(
            f"{name.replace('_', '-')};dur={duration:.2f}"
            for name, duration in timings.items()
        )
        response.headers["Server-Timing"] = ", ".join(server_timing)
        logger.info(
            "request_timing path=%s status=%s total_ms=%.2f source_timings=%s",
            request.url.path, response.status_code, total_ms,
            json.dumps(timings, sort_keys=True),
        )
        return response
    finally:
        _REQUEST_TIMINGS.reset(token)



@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="#102b3f"/><path d="M8 46 25 17l10 17 7-11 14 23H8Z" fill="#d9efff"/><path d="m25 17 5 9-5-3-5 3 5-9Zm17 6 3 6-3-2-3 2 3-6Z" fill="#fff"/><path d="M8 48h48" stroke="#71c7d8" stroke-width="3" stroke-linecap="round"/></svg>"""
    return Response(content=svg, media_type="image/svg+xml", headers={"Cache-Control": "public, max-age=86400"})


def _piste(piste_id):
    piste = next((item for item in PISTES if item.id == piste_id), None)
    if piste is None:
        raise HTTPException(404, "Unknown piste id")
    return piste


def _safe_weather_exception_detail(exc):
    """Bound and redact validation detail before writing it to runtime logs."""
    detail = str(exc).strip()
    database_url = os.getenv("DATABASE_URL")
    if database_url:
        detail = detail.replace(database_url, "[redacted-url]")
    detail = re.sub(r"(?i)\b(?:postgres(?:ql)?|https?)://[^\s'\"]+", "[redacted-url]", detail)
    detail = re.sub(
        r"(?i)\b(password|passwd|token|secret|api[_-]?key)\s*[=:]\s*[^,;\s]+",
        r"\1=[redacted]",
        detail,
    )
    return detail[:200] if detail else "empty_exception_message"


async def _weather_uncached(resort, mode):
    started = time.perf_counter()
    if mode not in ("demo", "open_meteo", "public"):
        raise HTTPException(422, "mode must be demo, open_meteo or public")
    coordinates = RESORTS.get(resort)
    if coordinates is None:
        raise HTTPException(503, "Panticosa sin cobertura meteorológica configurada.")
    pilot_commercial = os.getenv("PILOT_COMMERCIAL_MODE", "false").strip().lower() in {"1", "true", "yes", "on"}
    try:
        result = await forecast_bundle(*coordinates, mode)
    except Exception as exc:
        if pilot_commercial or mode in {"open_meteo", "public"}:
            logger.error("live_weather_unavailable mode=%s resort=%s error=%s; synthetic fallback disabled", mode, resort, type(exc).__name__)
            raise HTTPException(
                status_code=503,
                detail="Live weather source unavailable or invalid; synthetic fallback is disabled.",
            ) from exc
        logger.warning("weather_fallback_unexpected resort=%s error=%s", resort, type(exc).__name__)
        from .weather import _synthetic, _attach_snapshot
        result = _attach_snapshot(
            _synthetic(*RESORTS[resort], reason=type(exc).__name__), *RESORTS[resort]
        )
    expected_source = {"open_meteo": "open_meteo", "public": "open_meteo_public"}.get(mode)
    if expected_source and (
        result.get("metadata", {}).get("synthetic") is True
        or result.get("metadata", {}).get("source") != expected_source
    ):
        raise HTTPException(
            status_code=503,
            detail="Commercial weather provenance check failed; synthetic fallback is disabled.",
        )
    try:
        persistence = await persist_weather_snapshot(result)
    except Exception as exc:
        _record_timing("weather", (time.perf_counter() - started) * 1000)
        tb = exc.__traceback__
        while tb is not None and tb.tb_next is not None:
            tb = tb.tb_next
        origin = "unknown" if tb is None else (
            f"{os.path.basename(tb.tb_frame.f_code.co_filename)}:"
            f"{tb.tb_lineno}:{tb.tb_frame.f_code.co_name}"
        )
        detail = _safe_weather_exception_detail(exc) if isinstance(exc, ValueError) else "not_exposed"
        logger.error(
            "weather_snapshot_persistence_blocked resort=%s error=%s origin=%s detail=%s",
            resort, type(exc).__name__, origin, detail,
        )
        raise HTTPException(
            status_code=503,
            detail=("schema_missing; migración pendiente" if "schema_missing" in str(exc) else "Weather snapshot persistence unavailable; simulation was not started."),
        ) from exc
    result["metadata"].update(persistence)
    _record_timing("weather", (time.perf_counter() - started) * 1000)
    return result


async def _weather(resort, mode, cycle_id=None):
    """Reuse one persisted capture across endpoints in the same UI refresh cycle."""
    if cycle_id is None:
        return await _weather_uncached(resort, mode)
    key = (resort, mode, str(cycle_id))
    lock = _WEATHER_CYCLE_LOCKS.setdefault(key, asyncio.Lock())
    async with lock:
        now = time.monotonic()
        for cached_key, (expires_at, _) in list(_WEATHER_CYCLE_CACHE.items()):
            if now >= expires_at:
                _WEATHER_CYCLE_CACHE.pop(cached_key, None)
                stale_lock = _WEATHER_CYCLE_LOCKS.get(cached_key)
                if stale_lock is not None and not stale_lock.locked():
                    _WEATHER_CYCLE_LOCKS.pop(cached_key, None)
        cached = _WEATHER_CYCLE_CACHE.get(key)
        if cached is not None and now < cached[0]:
            _WEATHER_CYCLE_CACHE.move_to_end(key)
            return cached[1]
        result = await _weather_uncached(resort, mode)
        _WEATHER_CYCLE_CACHE[key] = (time.monotonic() + _WEATHER_CYCLE_TTL_SECONDS, result)
        _WEATHER_CYCLE_CACHE.move_to_end(key)
        while len(_WEATHER_CYCLE_CACHE) > _WEATHER_CYCLE_CACHE_MAX:
            evicted_key, _ = _WEATHER_CYCLE_CACHE.popitem(last=False)
            evicted_lock = _WEATHER_CYCLE_LOCKS.get(evicted_key)
            if evicted_lock is not None and not evicted_lock.locked():
                _WEATHER_CYCLE_LOCKS.pop(evicted_key, None)
        for old_key in list(_WEATHER_CYCLE_LOCKS):
            if old_key not in _WEATHER_CYCLE_CACHE and not _WEATHER_CYCLE_LOCKS[old_key].locked():
                _WEATHER_CYCLE_LOCKS.pop(old_key, None)
        return result


async def _weather_for_request(resort, mode, cycle_id=None):
    pilot_commercial = os.getenv("PILOT_COMMERCIAL_MODE", "false").strip().lower() in {"1", "true", "yes", "on"}
    if pilot_commercial and mode is None:
        if resort != "formigal":
            raise HTTPException(503, "ECMWF AIFS Single is not yet ingested for Panticosa.")
        stored = await load_latest_aifs_single_values(max_age_hours=15.0)
        if stored is None:
            raise HTTPException(503, "Fresh persisted ECMWF AIFS Single forecast unavailable for Formigal.")
        try:
            return build_aifs_hourly_weather(
                stored["values"],
                run_issued_at_utc=stored["run_issued_at_utc"],
                retrieved_at_utc=stored["retrieved_at_utc"],
                raw_sha256=stored["raw_sha256"],
                license_status=stored["license_status"],
                attribution=stored["attribution"],
                expected_latitude=42.77,
                expected_longitude=-0.36,
                max_grid_distance_km=25.0,
            )
        except (KeyError, TypeError, ValueError) as exc:
            logger.error("aifs_hourly_forcing_rejected resort=%s error=%s detail=%s", resort, type(exc).__name__, _safe_weather_exception_detail(exc))
            raise HTTPException(503, f"Persisted ECMWF AIFS data failed hourly forcing validation: {exc}") from exc
    if pilot_commercial and mode in {"demo", "open_meteo", "public"}:
        raise HTTPException(403, "Demo and Open-Meteo providers are excluded from commercial mode; use the configured ECMWF AIFS provider.")
    if cycle_id is None:
        return await _weather(resort, mode)
    return await _weather(resort, mode, cycle_id)


async def _snow_report_safe():
    started = time.perf_counter()
    try:
        result = await fetch_aramon_report()
        _record_timing("aramon", (time.perf_counter() - started) * 1000)
        return result
    except Exception as exc:
        _record_timing("aramon", (time.perf_counter() - started) * 1000)
        return {
            "provider": "aramon",
            "source_url": ARAMON_URL,
            "status": "source_unavailable",
            "freshness": "unavailable",
            "observations": {},
            "error_type": type(exc).__name__,
            "limitations": ["live_source_request_failed", "synthetic_prior_used_instead"],
        }


async def _result(piste, weather, snow_observation=None):
    async with _SIMULATION_SEMAPHORE:
        started = time.perf_counter()
        result, cache_hit = await asyncio.to_thread(
            _simulate_cached, piste, weather,
            int(os.getenv("MONTE_CARLO_MEMBERS", "500")), snow_observation,
        )
        _record_timing("simulation", (time.perf_counter() - started) * 1000)
        if cache_hit:
            _record_timing("simulation_cache_hits", 1)
        return result



FUSION_CONTEXT_SOURCE_TIMEOUT_SECONDS = 20.0


async def _fusion_source(name, source_factory):
    """Bound each independent lookup, including synchronous adapter failures."""
    try:
        payload = source_factory()
        if hasattr(payload, "__await__"):
            payload = await asyncio.wait_for(
                payload, timeout=FUSION_CONTEXT_SOURCE_TIMEOUT_SECONDS
            )
        if not isinstance(payload, dict):
            return {"source_id": name, "status": "INVALID_RESPONSE",
                    "error_type": "TypeError"}
        source_status = payload.get("status", payload.get("source_status"))
        if not isinstance(source_status, str) or not source_status.strip():
            source_status = "MISSING_STATUS"
        normalized_status = source_status.strip().upper()
        return {
            "source_id": name,
            "status": normalized_status,
            "payload": payload,
            "quality_assessment": {
                "technical_status": normalized_status,
                "decision_grade": False,
                "use": "CONTEXT_ONLY",
                "reason": (
                    "Source availability is not proof of decision-grade evidence. "
                    "This layer is not promoted to a numerical prediction input "
                    "without compatible units, timestamps, spatial support, QC "
                    "and independent validation."
                ),
            },
        }
    except asyncio.TimeoutError:
        return {"source_id": name, "status": "TIMEOUT",
                "error_type": "TimeoutError",
                "timeout_seconds": FUSION_CONTEXT_SOURCE_TIMEOUT_SECONDS}
    except Exception as exc:
        return {"source_id": name, "status": "UNAVAILABLE",
                "error_type": type(exc).__name__}


async def _fusion_dem_for_resort(resort: str) -> dict:
    """Acquire terrain around the resort reference station, not piste geometry."""
    from pyproj import Transformer
    station = AEMET_STATIONS[resort]
    transformer = Transformer.from_crs("EPSG:4326", "EPSG:25830", always_xy=True)
    x, y = transformer.transform(station["longitude"], station["latitude"])
    return await fetch_cnig_mdt05(x - 500.0, y - 500.0, x + 500.0, y + 500.0)


async def _fusion_sentinel2_for_resort(resort: str) -> dict:
    """Process a bounded Sentinel-2 COG AOI around the resort reference station."""
    station = AEMET_STATIONS[resort]
    now = datetime.now(timezone.utc)
    return await fetch_public_sentinel2_snow_cover(
        station["longitude"] - 0.015, station["latitude"] - 0.010,
        station["longitude"] + 0.015, station["latitude"] + 0.010,
        start_date=(now - timedelta(days=30)).isoformat(),
        end_date=now.isoformat(),
        cloud_cover_max=80.0,
    )


async def _fusion_saih_context() -> dict:
    """Expose live station readings and separately flagged historical summaries."""
    live = None
    live_error = None
    try:
        live = await fetch_saih_telenivometers()
    except Exception as exc:
        live_error = type(exc).__name__
    try:
        historical = await asyncio.to_thread(saih_telenivometer_historical_summary)
        historical_error = None
    except Exception as exc:
        historical = None
        historical_error = type(exc).__name__
    live_stations = (live or {}).get("stations", [])
    live_has_values = any(
        item.get("status") == "AVAILABLE"
        for item in live_stations if isinstance(item, dict)
    )
    if live_has_values and historical is not None:
        status = "AVAILABLE"
    elif live is not None or historical is not None:
        status = "PARTIAL"
    else:
        status = "UNAVAILABLE"
    return {
        "status": status,
        "live_station_pages": live,
        "historical_summary_only": historical,
        "live_error_type": live_error,
        "historical_error_type": historical_error,
        "notice": "Station-point readings and summary-only historical statistics; not piste-level measurements or raw hourly series.",
    }


async def _fusion_erhin_context() -> dict:
    payload = await asyncio.to_thread(load_erhin_field_campaigns)
    coverage = erhin_historical_coverage(limit=100)
    campaigns = erhin_field_campaign_summary(payload)
    return {
        "status": "AVAILABLE" if coverage.get("status") == "OK" and campaigns.get("campaigns") else "PARTIAL",
        "field_campaigns": campaigns,
        "historical_coverage": coverage,
        "numeric_use": "HISTORICAL_CONTEXT_ONLY",
        "reason": "ERHIN campaign table has no point coordinates; historical observations cannot be joined to individual pistes.",
    }


@app.get("/api/prediction/fusion")
async def unified_prediction_fusion(
    resort: str = Query(pattern="^(formigal|panticosa)$"),
    mode: str | None = Query(default=None, pattern="^(demo|open_meteo|public)$"),
):
    """Unified forecast plus live, provenance-preserving environmental evidence.

    The experimental physical engine consumes hourly forecast forcing only.
    Aramon sector depth reports remain contextual evidence and are never used
    as individual-piste initial conditions. Other sources remain separate until
    their spatial and temporal support is verified.
    """
    from .geospatial_pipeline import fetch_osm_pistes, fetch_sentinel_catalogue
    from .openskidata import openskidata_resort_area
    from .aemet_open_data import fetch_aemet_station_inventory

    geoprocessing_enabled = os.getenv("ENABLE_GEOPROCESSING_API", "false").strip().lower() in {"1", "true", "yes", "on"}
    source_factories = [
        ("AEMET_HOURLY_STATION_OBSERVATIONS", fetch_aemet_station_observations),
        ("AEMET_OPEN_DATA_STATION_INVENTORY", fetch_aemet_station_inventory),
        ("SAIH_TELENIVOMETER_LIVE_AND_HISTORICAL", _fusion_saih_context),
        ("ERHIN_FIELD_AND_HISTORICAL_CONTEXT", _fusion_erhin_context),
        ("CNIG_MDT05_TERRAIN", lambda: _fusion_dem_for_resort(resort)),
        ("COPERNICUS_SENTINEL2_PROCESSED_SNOW_COVER", lambda: _fusion_sentinel2_for_resort(resort)),
        ("PERSISTED_INDEPENDENT_SOURCE_EVIDENCE", lambda: load_source_evidence(resort)),
    ]
    if geoprocessing_enabled:
        source_factories.extend([
            ("OPENSTREETMAP_PISTES", lambda: fetch_osm_pistes(resort)),
            ("COPERNICUS_STAC_CATALOGUE", lambda: fetch_sentinel_catalogue(resort)),
            ("OPENSKIDATA_AREAS", lambda: openskidata_resort_area(resort)),
        ])
    # Acquire forecast and optional evidence concurrently. The route latency is
    # bounded by the slowest independent source, not their summed durations.
    weather_task = None
    if RESORTS.get(resort) is not None:
        pilot_commercial = os.getenv("PILOT_COMMERCIAL_MODE", "false").strip().lower() in {"1", "true", "yes", "on"}
        requested_mode = mode if mode is not None else (None if pilot_commercial else MODE)
        weather_task = asyncio.gather(
            _weather_for_request(resort, requested_mode),
            _snow_report_safe(),
        )
    source_results = await asyncio.gather(
        *(_fusion_source(name, factory) for name, factory in source_factories)
    )
    if not geoprocessing_enabled:
        source_results.append({
            "source_id": "COMMUNITY_GEOMETRY_AND_SENTINEL1_CATALOGUE",
            "status": "DISABLED",
            "reason": "ENABLE_GEOPROCESSING_API is false; no OSM/OpenSkiData/Sentinel-1 catalogue request was made.",
        })

    prediction_status = "AVAILABLE"
    prediction = None
    weather_bundle = None
    snow_report = None
    if RESORTS.get(resort) is None:
        prediction_status = "UNAVAILABLE"
        prediction_reason = "No independently configured hourly weather coordinates/provider for this resort."
    else:
        selected_mode = "ecmwf_aifs_single" if (mode is None and pilot_commercial) else (mode or MODE)
        try:
            weather_bundle, snow_report = await weather_task
        except HTTPException as exc:
            # Preserve evidence when an approved forecast provider is unavailable.
            prediction_status = "UNAVAILABLE"
            prediction_reason = str(exc.detail)
        except Exception as exc:
            # A provider adapter can fail outside the HTTPException contract
            # (for example, during parsing or client initialization). Keep the
            # evidence response available and abstain from producing a forecast.
            logger.error(
                "Unexpected weather acquisition failure for resort=%s error_type=%s",
                resort, type(exc).__name__,
            )
            prediction_status = "UNAVAILABLE"
            prediction_reason = (
                "Weather acquisition failed unexpectedly; no prediction was produced "
                + f"({type(exc).__name__})."
            )
        else:
            if weather_bundle.get("metadata", {}).get("source") == "ecmwf_aifs_single":
                prediction_status = "UNAVAILABLE"
                prediction_reason = (
                    "No eligible piste-specific snow-depth observation is available. "
                    "A fresh sector-level Aramon report cannot initialize individual pistes; "
                    "commercial prediction abstains rather than using a synthetic initial snowpack."
                )
            elif weather_bundle.get("metadata", {}).get("synthetic") is True or weather_bundle.get("metadata", {}).get("source") == "synthetic_demo":
                prediction_status = "UNAVAILABLE"
                prediction_reason = "Synthetic demo weather is not accepted as a real forecast input; no decision-support prediction was produced."
            else:
                weather = weather_bundle["data"]
                pistes = [item for item in PISTES if item.resort == resort]
                results = await asyncio.gather(*(
                    _result(item, weather, None)
                    for item in pistes
                ))
                normalized = build_normalized_observations(resort, weather_bundle, snow_report)
                await persist_predictions(list(zip(pistes, results)), selected_mode, normalized, weather_snapshot_sha256=weather_bundle.get("metadata", {}).get("snapshot_sha256"), provider=weather_bundle.get("metadata", {}).get("source"))
                prediction_status = "EXPERIMENTAL"
                prediction_reason = (
                    "Experimental model output only: the current engine initializes snowpack with a synthetic, "
                    "unobserved prior. It is not a piste snow-depth observation, is not independently calibrated, "
                    "and must not be used as an operational decision."
                )
                prediction = {
                    "status": "EXPERIMENTAL",
                    "initial_state": "synthetic_unobserved_prior",
                    "mode": selected_mode,
                    "model_version": MODEL_VERSION,
                    "weather_provenance": weather_bundle.get("metadata", {}),
                    "snow_report_provenance": {
                        "source": snow_report.get("source", "aramon_public_daily_snow_report"),
                        "status": snow_report.get("status"),
                        "report_issued_at": snow_report.get("report_issued_at"),
                        "freshness": snow_report.get("freshness"),
                        "is_live": snow_report.get("is_live", False),
                        "stale": snow_report.get("stale", False),
                    },
                    "piste_count": len(pistes),
                    "pistes": [
                        {"piste_id": item.id, "sector": item.sector, "name": item.name,
                         "horizons": result.get("horizons", {})}
                        for item, result in zip(pistes, results)
                    ],
                }

    accepted_source_statuses = {"AVAILABLE", "ONLINE", "OK", "SUCCESS", "HISTORICAL_ONLY"}
    source_failures = [
        {"source_id": item.get("source_id"), "status": item.get("status")}
        for item in source_results
        if item.get("status") not in accepted_source_statuses
    ]
    persisted_layer = next(
        (item for item in source_results
         if item.get("source_id") == "PERSISTED_INDEPENDENT_SOURCE_EVIDENCE"),
        None,
    )
    if persisted_layer and isinstance(persisted_layer.get("payload"), dict):
        for source in persisted_layer["payload"].get("sources", []):
            if isinstance(source, dict) and source.get("status") not in accepted_source_statuses:
                source_failures.append({
                    "source_id": source.get("id"),
                    "status": source.get("status"),
                })
    return {
        "system": "NIEVE_UNIFIED_PREDICTION_EVIDENCE",
        "status": "PARTIAL" if prediction_status != "AVAILABLE" or source_failures else "AVAILABLE",
        "resort": resort,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "prediction_status": prediction_status,
        "prediction_reason": prediction_reason,
        "decision_readiness": {
            "status": "NOT_DECISION_READY",
            "decision_grade": False,
            "scope": resort,
            "model_validation_status": "NOT_VALIDATED_FOR_OPERATIONAL_DECISIONS",
            "initial_snowpack_status": (
                "SYNTHETIC_UNOBSERVED_PRIOR" if prediction is not None
                else "NO_ELIGIBLE_PREDICTION"
            ),
            "reasons": [
                "The current snowpack engine has no independently validated local calibration.",
                "The current route does not have eligible piste-specific snow-depth observations for initialization.",
                "Regional, station-point, satellite and community-geometry evidence is not interchangeable with piste-level ground truth.",
                "A successful source fetch or software test does not establish predictive skill.",
            ],
            "permitted_use": "EXPLORATORY_SCREENING_ONLY",
        },
        "prediction": prediction,
        "weather_forecast_status": (
            "UNAVAILABLE" if not isinstance(weather_bundle, dict) or len(weather_bundle.get("data", [])) != 336
            else "STALE" if weather_bundle.get("metadata", {}).get("stale") is True
            else "UNAVAILABLE" if weather_bundle.get("metadata", {}).get("synthetic") is True
            or weather_bundle.get("metadata", {}).get("source") == "synthetic_demo"
            else "AVAILABLE"
        ),
        "weather_forecast_hourly_rows": len(weather_bundle.get("data", [])) if isinstance(weather_bundle, dict) else 0,
        "weather_forecast_provenance": weather_bundle.get("metadata", {}) if isinstance(weather_bundle, dict) else None,
        "prediction_inputs_current_engine": [
            "hourly_weather_forecast",
            "synthetic_unobserved_initial_snowpack_prior",
        ] if prediction is not None else [],
        "evidence_layers": source_results,
        "source_failures": source_failures,
        "not_yet_used_as_numerical_prediction_inputs": [
            "AEMET station observations: point weather context; not yet assimilated into hourly forcing.",
            "SAIH telenivometer values and historical summaries: station-point evidence; no verified piste spatial join or complete raw time series.",
            "ERHIN field campaigns: historical basin field measurements without point coordinates in the published table.",
            "Sentinel-2 NDSI/SCL snow-cover fraction: processed raster evidence, not snow depth or SWE.",
            "CNIG MDT05: terrain elevation/slope/aspect around resort station; no verified piste geometry to sample.",
            "OpenStreetMap/OpenSkiData community geometry: not operator-certified piste alignments.",
            "Sentinel-1 STAC catalogue metadata: no remotely acquired and processed raster features in this route.",
            "ECMWF IFS/AIFS/ENS raw NWP values persist separately; AIFS Single is consumed as hourly forcing only for Formigal in commercial mode, while IFS/ENS are not assimilated.",
            "Aramon sector snow-depth reports are contextual evidence only; they are not used as individual-piste initial conditions.",
            "GNSS client tracks: no customer-supplied validated track in this request.",
        ],
        "limitations": [
            "The route passes hourly weather forecast forcing and a synthetic unobserved initial snowpack prior to engine.simulate; Aramon sector reports are context only and are not passed as piste-level initial conditions.",
            "The 147-entry piste catalogue has no verified GPS geometry; its elevation values are explicitly unverified sector proxies.",
            "Sentinel-2 is acquired and processed when a full-AOI scene with required assets and cloud limits is available; no scene means no pixel-derived feature.",
            "DEM is bare-earth terrain, not snow-surface elevation or snow depth.",
            "SAIH station coordinates are source-reported UTM zone 30 without a verified datum/EPSG declaration; no coordinate transform or piste join is asserted.",
            "ERHIN 2013-2014 field campaigns are historical, provisional and lack point coordinates in the digitized table; they cannot be treated as current observations.",
            "AEMET observations are station point measurements with source real-time QC only; they are not snow-depth measurements.",
            "ECMWF NWP values are persisted separately and are not currently assimilated into the snowpack engine.",
            "No new source is promoted to a numerical snowpack input without compatible units, timestamp, spatial support, quality control and independent validation.",
            "Predictions remain experimental physical screening estimates, not operator opening, safety or avalanche decisions.",
        ],
    }


@app.get("/health", include_in_schema=False)
@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "mode": MODE,
        "model_version": MODEL_VERSION,
        "build_sha": BUILD_SHA,
        "forecast_mode": MODE,
        "commercial_forecast_configured": False,
        "pilot_commercial_mode": os.getenv("PILOT_COMMERCIAL_MODE", "false").strip().lower() in {"1", "true", "yes", "on"},
        "ingestion_scheduler_enabled": os.getenv("INGESTION_SCHEDULER_ENABLED", "false").lower() in {"1", "true", "yes", "on"},
        "geoprocessing_api_enabled": os.getenv("ENABLE_GEOPROCESSING_API", "false").lower() in {"1", "true", "yes", "on"},
        "persistence_auto_init_enabled": os.getenv("PERSISTENCE_AUTO_INIT", "false").lower() in {"1", "true", "yes", "on"},
        "pistes_seeded": len([p for p in PISTES if p.resort == "formigal"]),
        "pistes_catalog_total": len(PISTES),
        "pistes_by_resort": {name: len([p for p in PISTES if p.resort == name]) for name in ("formigal", "panticosa")},
        "persistence": {
            **persistence_status(),
            "state": (readiness := await persistence_readiness())["status"],
            "mode": readiness["status"],
            "schema_ready": readiness["status"] == "ready",
            "detail": readiness["detail"],
            "last_checked_at": readiness["last_checked_at"],
            "readiness": readiness,
        },
        "warning": "experimental; not for operational decisions",
    }


@app.get("/ready")
async def ready():
    readiness = await persistence_readiness()
    if readiness["status"] != "ready":
        raise HTTPException(status_code=503, detail={"persistence": readiness})
    return {"status": "ready", "persistence": readiness}


@app.get("/api/brand")
def brand():
    return {"name": BRAND_NAME, "status": "working_name"}


@app.get("/api/metadata")
def metadata():
    return {
        "model_version": MODEL_VERSION,
        "build_sha": BUILD_SHA,
        "forecast_mode": MODE,
        "commercial_forecast_configured": False,
        "ingestion_scheduler_enabled": os.getenv("INGESTION_SCHEDULER_ENABLED", "false").lower() in {"1", "true", "yes", "on"},
        "geoprocessing_api_enabled": os.getenv("ENABLE_GEOPROCESSING_API", "false").lower() in {"1", "true", "yes", "on"},
        "persistence_auto_init_enabled": os.getenv("PERSISTENCE_AUTO_INIT", "false").lower() in {"1", "true", "yes", "on"},
        "catalog_count": PISTES_CATALOG_METADATA["catalog_total"],
        "catalog_count_by_resort": PISTES_CATALOG_METADATA["catalog_by_resort"],
        "official_piste_inventory": PISTES_CATALOG_METADATA,
        "scope": ["formigal", "panticosa"],
        "scope_note": "Both resort inventories are included. Individual piste elevations, lengths and official geometries remain unverified/unavailable.",
        "catalog_provenance": {
            "names_and_difficulty": "Compared against the official Aramón Formigal-Panticosa piste report and technical map, checked 2026-12-19.",
            "official_inventory_url": "https://www.aramon.com/formigal-panticosa/partes/parteNieve?prevision=3",
            "official_inventory_total": 147,
            "official_inventory_by_resort": {"formigal": 101, "panticosa": 46},
            "elevation": "No verified individual-piste elevations are held in this catalogue.",
            "legacy_model_altitude": "Unverified internal proxy; not published as piste elevation.",
            "length": "not_available",
            "gps_geometry": "not_available",
            "gps_geometry_external_source": "OpenStreetMap/OpenSnowMap community piste data (ODbL); not yet matched and imported per catalogue piste.",
            "resort_domain_altitude_m": {
                "minimum": 1145,
                "maximum": 2265,
                "scope": "whole_domain_not_individual_piste",
                "source": "Aramon official map and technical sheet",
            },
        },
        "operational_status": "official_aemet_meteoalerta_feed_endpoint_configured; aramon_live_piste_status_not_ingested",
        "model_confidence": "low_unvalidated",
        "snow_observation_adapter": "aramon_live_sector_depth_parser_fail_closed",
        "historical_observation_adapter": "infonieve_catalogued_not_ingested",
        "ingestion": "aemet_hourly_station_observations_and_regional_daily_mountain_forecast; no Open-Meteo Free or Customer API in commercial mode",
        "normalized_observation": "live_persistence_enabled_when_postgresql_connected",

    }


@app.get("/api/sources")
def sources():
    return {
        "open_meteo": {
            "kind": "hourly_forecast_not_station_observation",
            "status": "implemented_fail_closed",
            "runtime_mode": MODE,
            "commercial_credentials_configured": bool(os.getenv("OPEN_METEO_API_KEY", "").strip()),
            "synthetic_fallback_in_commercial_mode": False,
            "resilience": "8s_timeout_300s_ttl_6h_stale_real_cache_then_http_503_no_synthetic_fallback_in_commercial_mode",
            "request_timeout_seconds": 8,
            "cache_ttl_seconds": 300,
            "url": "https://open-meteo.com/en/docs",
        },
        "aramon_snow_report": {
            "kind": "sector_snow_depth_observation",
            "status": "implemented_live_fetch_parser_fail_closed",
            "resilience": "8s_timeout_600s_ttl_stale_cache_fallback",
            "request_timeout_seconds": 8,
            "cache_ttl_seconds": 600,
            "url": ARAMON_URL,
            "scope": "sector_level_only_not_piste_level",
            "freshness_limit_hours": 36,
        },
        "aramon_opening": {
            "kind": "operational_status",
            "status": "not_connected",
            "url": "https://www.aramon.com/formigal-panticosa/partes/parteNieve",
        },
        "infonieve_history": {
            "kind": "historical_snow_and_opening_reports",
            "status": "catalogued_not_ingested",
            "url": INFONIEVE_HISTORY_URL,
        },
        "aemet": {
            "kind": "meteorological_observation_forecast",
            "status": "not_connected",
            "url": "https://opendata.aemet.es/",
        },
        "saih": {
            "kind": "hydrometeorological_observation",
            "status": "not_connected",
            "url": None,
        },
        "opening_history": {
            "kind": "historical_operational",
            "status": "not_connected",
            "url": INFONIEVE_HISTORY_URL,
        },
        "snow_observations": {
            "kind": "local_snow_observation",
            "status": "aramon_sector_adapter_only",
            "url": ARAMON_URL,
        },
    }


@app.get("/api/v1/sources/public")
def public_sources():
    """Read-only catalogue of publicly discoverable substitute data sources."""
    return public_source_summary(load_public_source_catalog())


@app.get("/api/v1/observations/aemet/mountain")
async def aemet_mountain_observations():
    """Read-only AEMET mountain bulletin station observations; never interpolated to pistes."""
    return await fetch_aemet_mountain_bulletin()


@app.get("/api/v1/observations/aemet/stations")
async def aemet_open_data_stations():
    """Read-only official AEMET station inventory; requires the owner API key."""
    return await fetch_aemet_station_inventory()


@app.get("/api/v1/observations/aemet/climatology/daily")
async def aemet_daily_climatology(station_id: str, start_date: str, end_date: str):
    """Read-only historical daily climatology; not a snow-depth series."""
    try:
        validate_daily_query(station_id, start_date, end_date)
        return await fetch_aemet_daily_climatology(station_id, start_date, end_date)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/v1/observations/saih/telenivometer-historical-summaries")
def saih_telenivometer_historical_summaries():
    """Historical station aggregates; not live data or run-level validation rows."""
    return saih_telenivometer_historical_summary()


@app.get("/api/v1/observations/erhin/che-weekly-latest")
def che_erhin_weekly_latest():
    """Read-only official CHE ERHIN basin report; model output, never piste ground truth."""
    return che_erhin_weekly_summary()


@app.get("/api/v1/observations/erhin/national-vafn")
def miteco_erhin_national_vafn():
    """Read-only national ERHIN VAFN snapshots; not Pyrenees-only or piste-level."""
    return get_miteco_erhin_national_vafn_snapshots()


@app.get("/api/v1/observations/erhin/historical-coverage")
def erhin_historical_coverage_endpoint(category: str | None = None, status: str | None = None, limit: int = 50, offset: int = 0):
    """Read-only acquired-document coverage, provenance, blockers and known gaps (no synthetic completion)."""
    return erhin_historical_coverage(category=category, status=status, limit=limit, offset=offset)


@app.get("/api/v1/observations/erhin/field-campaigns")
def erhin_field_campaigns(basin: str | None = None):
    """Read-only historical ERHIN field measurements with original provenance."""
    return erhin_field_campaign_summary(load_erhin_field_campaigns(), basin=basin)


@app.get("/api/v1/geospatial/snow-stations")
def public_snow_stations():
    """Read-only SAIH snow-station inventory; coordinates retain source CRS ambiguity."""
    return saih_snow_station_summary(load_saih_snow_stations())


@app.get("/api/v1/observations/saih/telenivometers")
async def saih_telenivometer_observations():
    """Read-only current SAIH snow depth/SWE station observations."""
    return await fetch_saih_telenivometers()


@app.get("/api/v1/geospatial/cnig-mdt05")
async def cnig_mdt05_public_dem(xmin: float, ymin: float, xmax: float, ymax: float):
    """Read-only official CNIG MDT05 terrain window in EPSG:25830."""
    try:
        return await fetch_cnig_mdt05(xmin, ymin, xmax, ymax)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/v1/observations/aramon/public-history/2015-12-26")
async def aramon_public_historical_report_20151226():
    """Read-only parse of a dated public Aramón report; reuse rights remain unverified."""
    return await fetch_aramon_public_historical_report()


@app.get("/api/v1/geospatial/icearagon/wfs/catalogue")
async def icearagon_wfs_feature_catalogue():
    """Discover official ICEARAGON WFS feature types without asserting their contents."""
    return await discover_icearagon_wfs_feature_types()


@app.get("/api/v1/geospatial/icearagon/ski-stations")
async def icearagon_official_ski_stations():
    """Read-only official Aragón ski-resort inventory WFS feed."""
    return await fetch_icearagon_ski_stations()


@app.get("/api/v1/geospatial/icearagon/services")
async def icearagon_official_raster_services():
    """Read-only official ICEARAGON WCS terrain, WMS orthophoto and ATOM catalogue discovery."""
    return await fetch_icearagon_official_services()


@app.get("/api/v1/sources/mapa/nieve-archive")
async def mapa_nieve_public_archive(max_pages: int = 60, resolve_pdf: bool = True):
    """Discover public MAPA/ERHIN Ebro snow reports, respecting robots.txt."""
    try:
        return await discover_mapa_nieve_archive(max_pages=max_pages, resolve_pdf=resolve_pdf)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/v1/observations/erhin/basin-historicals")
async def erhin_basin_historicals(max_reports: int = 50):
    """Read-only parsing of public ERHIN/ASTER basin-scale historical reports."""
    try:
        return await fetch_erhin_basin_historical_series(max_reports=max_reports)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/v1/observations/erhin/legacy-historicals")
async def miteco_erhin_legacy_historicals(max_reports: int = 100):
    """Fetch and parse public 2011–2014 ERHIN PDFs/ZIPs with robots.txt enforcement."""
    try:
        return await fetch_miteco_erhin_legacy_historicals(max_reports=max_reports)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/v1/observations/erhin/legacy-archive")
async def miteco_erhin_legacy_archive():
    """Discover official 2011–2014 ERHIN archive links under robots.txt policy."""
    return await discover_miteco_erhin_legacy_archive()


@app.get("/api/v1/observations/erhin/historical-archive")
async def miteco_erhin_historical_archive(max_reports: int = 300):
    """Discover and parse all public MITECO/ERHIN seasonal Ebro archives."""
    try:
        return await fetch_miteco_erhin_ebro_weekly_reports(max_reports=max_reports)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/v1/observations/erhin/ebro-weekly")
async def miteco_erhin_ebro_weekly(max_reports: int = 300):
    """Read-only MITECO/ERHIN weekly Ebro basin reports across public seasons."""
    try:
        return await fetch_miteco_erhin_ebro_weekly_reports(max_reports=max_reports)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/v1/observations/erhin/book-1984-2008")
async def miteco_erhin_book_historicals():
    """Read-only extraction of the 2007 Ebro ASTER table in the public ERHIN 1984-2008 book."""
    return await fetch_miteco_erhin_book_historicals()


@app.get("/api/v1/geospatial/erhin/inventory")
async def miteco_erhin_gis_inventory():
    """Fetch official ERHIN GML inventories after robots.txt verification."""
    return await fetch_miteco_erhin_gis_inventory()


@app.get("/api/v1/observations/erhin/field-campaigns/georeferenced")
async def erhin_georeferenced_field_campaigns():
    """Join public 2013/14 ERHIN field measurements to official GIS only by exact station match."""
    try:
        field_campaign = load_erhin_field_campaigns()
        gis_inventory = await fetch_miteco_erhin_gis_inventory()
        return join_erhin_field_campaigns_to_gis(field_campaign, gis_inventory)
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/api/v1/geospatial/erhin/layers")
async def miteco_erhin_layers():
    """Read-only official MITECO ERHIN WMS layer catalogue."""
    return await fetch_miteco_erhin_wms_layers()


@app.get("/api/v1/satellite/sentinel2/public-snow-cover")
async def public_sentinel2_snow_cover(
    west: float, south: float, east: float, north: float,
    start_date: str, end_date: str,
    cloud_cover_max: float = 80.0,
    ndsi_threshold: float = 0.4,
):
    """Fetch one public Sentinel-2 L2A COG scene and report snow-cover screening only."""
    try:
        return await fetch_public_sentinel2_snow_cover(
            west, south, east, north,
            start_date=start_date, end_date=end_date,
            cloud_cover_max=cloud_cover_max, ndsi_threshold=ndsi_threshold,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/v1/satellite/clms/hr-wsi/catalogue")
async def clms_hr_wsi_catalogue(
    west: float, south: float, east: float, north: float,
    start_date: str = "2016-09-01",
    end_date: str | None = None,
    product_types: str = "FSC,GFSC,SWS,WDS,SPS2,SPS1S2,CC",
    max_results: int = 500,
):
    """Discover public CLMS HR-WSI product metadata; raster download needs CDSE auth."""
    try:
        # Validate before dispatch so route-level validation remains effective even
        # when the provider adapter is replaced by a test double or future connector.
        validate_clms_query(
            west, south, east, north, start_date,
            end_date or date.today().isoformat(), product_types,
        )
        return await search_clms_hr_wsi_catalogue(
            west=west, south=south, east=east, north=north,
            start_date=start_date, end_date=end_date,
            product_types=product_types, max_results=max_results,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/v1/satellite/clms/hr-wsi/catalogue-files")
async def clms_hr_wsi_catalogue_files(product_types: str = "FSC,GFSC,SWS,WDS,SPS2,SPS1S2,CC"):
    """Discover public CLMS HR-WSI CSV catalogue files without downloading raster payloads."""
    try:
        validate_clms_product_types(product_types)
        return await discover_clms_csv_catalogue_files(product_types=product_types)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/stations")
def stations():
    labels = {"formigal": "Formigal", "panticosa": "Panticosa"}
    return [
        {
            "id": resort,
            "name": labels[resort],
            "sectors": sorted({p.sector for p in PISTES if p.resort == resort}),
            "piste_count": sum(1 for p in PISTES if p.resort == resort),
            "weather_coverage": "CONFIGURED" if RESORTS.get(resort) is not None else "NOT_CONFIGURED",
            "coverage_note": None if RESORTS.get(resort) is not None else "Panticosa sin cobertura meteorológica configurada",
        }
        for resort in ("formigal", "panticosa")
    ]


@app.get("/api/pistes")
async def pistes(resort: str = "formigal", sector: str | None = None, station: str | None = None):
    if station and resort != "formigal" and station.lower() != resort.lower():
        raise HTTPException(422, "resort and station query parameters conflict")
    resort = (station or resort).lower()
    if resort not in RESORTS:
        raise HTTPException(422, "resort must be formigal or panticosa")
    rows = [p for p in PISTES if p.resort == resort.lower()]
    if sector:
        rows = [p for p in rows if p.sector.lower() == sector.lower()]
    geo = await get_piste_geospatial([p.id for p in rows])
    output = []
    for p in rows:
        item = geo.get(p.id, {})
        statuses = [
            item.get("elevation_status", "unverified_proxy"),
            item.get("length_status", "unverified_proxy"),
            item.get("geometry_status", "unverified_proxy"),
        ]
        overall = "verified" if all(value == "verified" for value in statuses) else (
            "partial" if any(value in ("verified", "partial") for value in statuses) else "unverified_proxy"
        )
        output.append({
            "id": p.id, "resort": p.resort, "sector": p.sector,
            "name": p.name, "difficulty": p.difficulty,
            "cota_max_m": item.get("cota_max_m"), "cota_min_m": item.get("cota_min_m"),
            "length_m": item.get("length_m"),
            "elevation_source": item.get("elevation_source"),
            "length_source": item.get("length_source"),
            "geometry_source": item.get("geometry_source"),
            "geometry_status": item.get("geometry_status", "unverified_proxy"),
            "geometry_geojson": item.get("geometry_geojson"),
            "geometry_is_valid": item.get("geometry_is_valid"),
            "geometry_type": item.get("geometry_type"),
            "geometry_points": item.get("geometry_points", 0),
            "geometry_length_m": item.get("geometry_length_m"),
            "elevation_status": item.get("elevation_status", "unverified_proxy"),
            "length_status": item.get("length_status", "unverified_proxy"),
            "provenance_status": overall,
            "name_source": "Aramon public snow report transcription",
            "difficulty_source": "Aramon public snow report transcription",
            "legacy_model_altitude_proxy_status": "unverified_internal_proxy_not_for_display",
        })
    return output


@app.get("/api/observations/snow/latest")
async def latest_snow_observations():
    """Return parsed Aramon sector depth observations and their freshness."""
    return await _snow_report_safe()


@app.get("/api/geospatial/status")
async def geospatial_status():
    """PostGIS geometry, elevation and length integrity counts."""
    return await geospatial_integrity_status()


@app.get("/api/observations/status")
async def observation_storage_status():
    """Read-only PostgreSQL counts for normalized source records."""
    return await normalized_observation_status()


def _build_explanatory_factors(weather_bundle, piste, geospatial=None):
    rows = weather_bundle.get("data") or []
    metadata = weather_bundle.get("metadata") or {}
    horizons = {}
    for key, hours in HORIZONS.items():
        window = rows[:hours]
        if not window:
            horizons[key] = {"status": "unavailable"}
            continue
        temperatures = [float(row["temperature_c"]) for row in window
                        if row.get("temperature_c") is not None]
        rain = [float(row["rain_mm"]) for row in window if row.get("rain_mm") is not None]
        times = [row.get("time") for row in window]
        horizons[key] = {
            "status": "available" if temperatures and rain else "partial",
            "rain_total_mm": sum(rain) if rain else None,
            "hours_temperature_above_zero": sum(value > 0 for value in temperatures),
            "temperature_start_c": temperatures[0] if temperatures else None,
            "temperature_end_c": temperatures[-1] if temperatures else None,
            "temperature_trend_c": (temperatures[-1] - temperatures[0]) if len(temperatures) >= 2 else None,
            "valid_time_start": times[0] if times else None,
            "valid_time_end": times[-1] if times else None,
        }
    geospatial = geospatial if isinstance(geospatial, dict) else {}
    freezing_levels = metadata.get("hourly_freezing_level_height_m")
    freezing_levels = freezing_levels if isinstance(freezing_levels, list) else []
    for key, hours in HORIZONS.items():
        window_levels = [
            float(value) for value in freezing_levels[:hours]
            if value is not None and math.isfinite(float(value))
        ]
        if key in horizons:
            horizons[key]["freezing_level_height_m_min"] = min(window_levels) if window_levels else None
            horizons[key]["freezing_level_height_m_max"] = max(window_levels) if window_levels else None
    freezing_level_start = (
        float(freezing_levels[0])
        if freezing_levels and freezing_levels[0] is not None and math.isfinite(float(freezing_levels[0]))
        else None
    )
    downscaling = build_piste_forcing(
        reference_temperature_c=(rows[0].get("temperature_c") if rows else None),
        weather_cell_altitude_m=metadata.get("weather_cell_altitude_m"),
        piste_altitude_m=None,
        elevation_status=geospatial.get("elevation_status", "unverified_proxy"),
        freezing_level_height_m=freezing_level_start,
        slope_degrees=geospatial.get("slope_degrees"),
        aspect_degrees=geospatial.get("aspect_degrees"),
    )
    return {
        "source": metadata.get("source"),
        "fetched_at": metadata.get("fetched_at"),
        "data_type": metadata.get("data_type"),
        "horizons": horizons,
        "freezing_level_height_m": freezing_level_start,
        "freezing_level_status": metadata.get("freezing_level_status", "unavailable"),
        "piste_altitude_m": None,
        "piste_altitude_status": geospatial.get("elevation_status", "unknown"),
        "weather_cell_altitude_m": metadata.get("weather_cell_altitude_m"),
        "weather_cell_altitude_status": metadata.get("weather_cell_altitude_status", "unavailable"),
        "downscaling": downscaling,
        "note": "Rain and temperature factors are forecast-derived; freezing level, weather-cell altitude and verified piste altitude are unavailable.",
    }


@app.get("/api/predictions/{piste_id}")
async def prediction(
    piste_id: str,
    mode: str | None = Query(default=None, pattern="^(demo|open_meteo|public)$"),
    cycle_id: uuid.UUID | None = Query(default=None),
):
    piste = _piste(piste_id)
    selected_mode = mode or MODE
    weather_bundle, snow_report = await asyncio.gather(
        _weather_for_request(piste.resort, selected_mode, cycle_id), _snow_report_safe(),
    )
    weather = weather_bundle["data"]
    snow_observation = sector_observation(snow_report, piste.resort, piste.sector)
    # Aramon reports sector-level depth ranges, not measurements for this piste.
    # Preserve the report as context, but never use it to initialize a piste-level model.
    result = await _result(piste, weather, None)
    geo = (await get_piste_geospatial([piste.id])).get(piste.id, {})
    source_evidence = await load_source_evidence(piste.resort)
    normalized = build_normalized_observations(piste.resort, weather_bundle, snow_report)
    await persist_predictions([(piste, result)], selected_mode, normalized, weather_snapshot_sha256=weather_bundle.get("metadata", {}).get("snapshot_sha256"), provider=weather_bundle.get("metadata", {}).get("source"))
    return {
        "prediction_status": "EXPERIMENTAL",
        "prediction_quality": "SYNTHETIC_UNOBSERVED_INITIAL_SNOWPACK_PRIOR_NOT_CALIBRATED",
        "prediction_warning": "Experimental screening output only; not a piste observation or operational decision.",
        "mode": selected_mode,
        "model": BRAND_NAME,
        "model_version": MODEL_VERSION,
        "forecast_provider": (
            "Open-Meteo public API" if weather_bundle["metadata"].get("source") == "open_meteo_public"
            else ("Open-Meteo commercial API" if weather_bundle["metadata"].get("source") == "open_meteo" else "synthetic_demo")
        ),
        "piste_geospatial": {
            "cota_max_m": geo.get("cota_max_m"), "cota_min_m": geo.get("cota_min_m"),
            "length_m": geo.get("length_m"), "geometry_geojson": geo.get("geometry_geojson"),
            "geometry_is_valid": geo.get("geometry_is_valid"),
            "geometry_source": geo.get("geometry_source"),
            "elevation_status": geo.get("elevation_status", "unverified_proxy"),
            "length_status": geo.get("length_status", "unverified_proxy"),
            "geometry_status": geo.get("geometry_status", "unverified_proxy"),
        },
        "horizon_hours": HORIZONS,
        "snow_observation_status": snow_report.get("status"),
        "source_evidence": source_evidence,
        "weather_provenance": weather_bundle["metadata"],
        "weather_snapshot_id": weather_bundle["metadata"].get("snapshot_id"),
        "weather_snapshot": weather_bundle["metadata"],
        "snow_report_provenance": {
            "source": snow_report.get("source", "aramon_public_daily_snow_report"),
            "report_issued_at": snow_report.get("report_issued_at"),
            "fetched_at": snow_report.get("fetched_at"),
            "freshness": snow_report.get("freshness"),
            "is_live": snow_report.get("is_live", False),
            "stale": snow_report.get("stale", False),
            "synthetic": False,
            "served_from_cache": snow_report.get("served_from_cache", False),
            "spatial_scope": "sector_level_not_individual_piste",
        },
        "snow_observation": snow_observation,
        "snow_observation_use": {
            "status": "CONTEXT_ONLY_NOT_USED_AS_PISTE_INITIAL_CONDITION" if snow_observation else "NO_SECTOR_OBSERVATION_AVAILABLE",
            "used_as_piste_initial_condition": False,
            "reason": ("sector_report_not_individual_piste_measurement" if snow_observation
                       else "no_eligible_piste_level_observation"),
            "spatial_scope": snow_observation.get("spatial_scope") if snow_observation else None,
        },
        "snow_initial_state": {
            "source": "synthetic_model_prior",
            "data_type": "synthetic_estimate",
            "observed_at": None,
            "is_live": False,
            "stale": False,
            "synthetic": True,
            "sector_context_available": bool(snow_observation),
            "sector_context_observed_at": snow_observation.get("observed_at") if snow_observation else None,
            "sector_context_stale": bool(snow_report.get("stale", False)),
        },
        "initial_state": {
            "kind": "synthetic",
            "anchor_source": None,
            "anchor_date": None,
        },
        "explanatory_factors": _build_explanatory_factors(weather_bundle, piste, geo),
        "result": result,
    }


@app.get("/api/predictions")
async def all_predictions(
    resort: str = Query(pattern="^(formigal|panticosa)$"),
    mode: str | None = Query(default=None, pattern="^(demo|open_meteo|public)$"),
    cycle_id: uuid.UUID | None = Query(default=None),
):
    selected_mode = mode or MODE
    weather_bundle, snow_report = await asyncio.gather(
        _weather_for_request(resort, selected_mode, cycle_id), _snow_report_safe(),
    )
    weather = weather_bundle["data"]
    pistes_for_resort = [p for p in PISTES if p.resort == resort]
    # Sector depth reports are context only. They are not per-piste initial conditions.
    results = await asyncio.gather(*(
        _result(p, weather, None)
        for p in pistes_for_resort
    ))
    normalized = build_normalized_observations(resort, weather_bundle, snow_report)
    await persist_predictions(list(zip(pistes_for_resort, results)), selected_mode, normalized, weather_snapshot_sha256=weather_bundle.get("metadata", {}).get("snapshot_sha256"), provider=weather_bundle.get("metadata", {}).get("source"))
    source_evidence = await load_source_evidence(resort)
    snow_observations = {
        piste.id: sector_observation(snow_report, piste.resort, piste.sector)
        for piste in pistes_for_resort
    }
    alert_items, alert_evaluations = _build_alert_contract(
        pistes_for_resort, results, weather_bundle["metadata"], snow_report,
        snow_observations,
    )
    return {
        "prediction_status": "EXPERIMENTAL",
        "prediction_quality": "SYNTHETIC_UNOBSERVED_INITIAL_SNOWPACK_PRIOR_NOT_CALIBRATED",
        "prediction_warning": "Experimental screening output only; not a piste observation or operational decision.",
        "resort": resort,
        "mode": selected_mode,
        "model_version": MODEL_VERSION,
        "count": len(pistes_for_resort),
        "snow_observation_status": snow_report.get("status"),
        "source_evidence": source_evidence,
        "weather_provenance": weather_bundle["metadata"],
        "weather_snapshot_id": weather_bundle["metadata"].get("snapshot_id"),
        "weather_snapshot": weather_bundle["metadata"],
        "snow_report_provenance": {
            "source": snow_report.get("source", "aramon_public_daily_snow_report"),
            "report_issued_at": snow_report.get("report_issued_at"),
            "freshness": snow_report.get("freshness"),
            "is_live": snow_report.get("is_live", False),
            "stale": snow_report.get("stale", False),
            "served_from_cache": snow_report.get("served_from_cache", False),
        },
        "items": results,
        "alert_items": alert_items,
        "alert_evaluations": alert_evaluations,
    }


ALERT_HORIZONS = ("24h", "48h", "72h", "7d", "14d")
ALERT_TYPES = ("ROS_RISK", "LOW_PHYSICAL_CONTINUITY")


def _finite_number(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def _probability(value):
    number = _finite_number(value)
    return number if number is not None and 0.0 <= number <= 1.0 else None


def _alert_input_quality(weather_metadata, snow_report, snow_observation, *, piste_id=None):
    reasons = []
    if not isinstance(weather_metadata, dict) or not weather_metadata:
        reasons.append("weather_provenance_missing")
        weather_metadata = {}
    if not isinstance(snow_report, dict) or not snow_report:
        reasons.append("snow_report_provenance_missing")
        snow_report = {}
    provenance_status = weather_metadata.get("provenance_status")
    if provenance_status not in ("valid", "degraded", "unavailable"):
        reasons.append("weather_provenance_status_missing_or_invalid")
    elif provenance_status == "degraded":
        reasons.append("weather_provenance_degraded")
    elif provenance_status == "unavailable":
        reasons.append("weather_provenance_unavailable")
    if weather_metadata.get("synthetic") is True:
        reasons.append("synthetic_weather_forecast")
    if weather_metadata.get("stale") is True:
        reasons.append("stale_weather_forecast")
    if snow_report.get("stale") is True or snow_report.get("freshness") in ("stale", "unavailable"):
        reasons.append("stale_or_unavailable_snow_report")
    if not snow_observation:
        reasons.append("synthetic_snow_initial_state")
    elif (
        snow_observation.get("spatial_scope") != "individual_piste"
        or (piste_id is not None and snow_observation.get("piste_id") != piste_id)
    ):
        reasons.append("snow_observation_not_piste_specific")
    quality_status = "unavailable" if provenance_status == "unavailable" else ("degraded" if reasons else "valid")
    return quality_status, reasons


def _severity(value, moderate_at, high_at):
    if value is None:
        return None
    if value < moderate_at:
        return "low"
    if value < high_at:
        return "moderate"
    return "high"


def _build_alert_contract(pistes, results, weather_metadata, snow_report, snow_observations=None):
    """Single deterministic alert projection shared by predictions and alerts."""
    snow_observations = snow_observations or {}
    items, evaluations, seen = [], [], set()
    horizon_order = {name: index for index, name in enumerate(ALERT_HORIZONS)}

    for piste, result in zip(pistes, results):
        base_status, base_reasons = _alert_input_quality(
            weather_metadata, snow_report, snow_observations.get(piste.id),
            piste_id=piste.id,
        )
        horizons = result.get("horizons") if isinstance(result, dict) else None
        for horizon in ALERT_HORIZONS:
            values = horizons.get(horizon) if isinstance(horizons, dict) else None
            if not isinstance(values, dict):
                values = {}
            common = {
                "piste_id": piste.id, "piste": piste.name, "sector": piste.sector,
                "horizon": horizon,
            }
            ros_probability = _probability(values.get("ros_risk_probability"))
            severe_fraction = _probability(values.get("ros_severe_member_fraction"))
            ros_count = values.get("ros_severe_member_count")
            if not isinstance(ros_count, int) or isinstance(ros_count, bool) or ros_count < 0:
                ros_count = None
            ros_fields = {
                "ros_event_probability": ros_probability,
                "ros_severe_member_fraction": severe_fraction,
                "ros_severe_member_count": ros_count,
                "ros_event_threshold_mm": values.get("ros_event_threshold_mm"),
                "ros_severe_threshold_mm": values.get("ros_severe_threshold_mm"),
                "ros_rain_on_snow_mm": values.get("ros_rain_on_snow_mm"),
                "ros_source_rain_on_snow_mm": values.get("ros_source_rain_on_snow_mm"),
            }
            ros_missing = [key for key, value in ros_fields.items() if value is None]
            ros_status = "unavailable" if ros_probability is None or base_status == "unavailable" else (
                "degraded" if base_status == "degraded" or ros_missing else "valid"
            )
            evaluations.append({**common, "type": "ROS_RISK", "status": ros_status,
                                "reasons": base_reasons + (["missing_or_invalid_ros_fields"] if ros_missing else [])})
            if ros_probability is not None and ros_probability >= 0.30:
                severity = _severity(severe_fraction, 0.30, 0.60)
                items.append({
                    **common, "type": "ROS_RISK", "value": ros_probability,
                    **ros_fields, "severity": severity,
                    "severity_basis": "ros_severe_member_fraction",
                    "status": "unavailable" if severe_fraction is None else ros_status,
                    "status_reasons": base_reasons + (["ros_severe_member_fraction_missing"] if severe_fraction is None else []),
                })

            continuity = _probability(values.get("physical_continuity_probability"))
            failure = None if continuity is None else 1.0 - continuity
            depth_p = _probability(values.get("physical_depth_threshold_probability"))
            swe_p = _probability(values.get("physical_swe_threshold_probability"))
            ros_exclusion_p = _probability(values.get("physical_ros_severe_exclusion_probability"))
            counts = values.get("physical_continuity_counts")
            if not isinstance(counts, dict):
                counts = None
            continuity_fields = {
                "physical_depth_threshold_probability": depth_p,
                "physical_swe_threshold_probability": swe_p,
                "physical_ros_severe_exclusion_probability": ros_exclusion_p,
                "physical_continuity_counts": counts,
            }
            continuity_missing = [key for key, value in continuity_fields.items() if value is None]
            continuity_status = "unavailable" if continuity is None or base_status == "unavailable" else (
                "degraded" if base_status == "degraded" or continuity_missing else "valid"
            )
            evaluations.append({**common, "type": "LOW_PHYSICAL_CONTINUITY",
                                "status": continuity_status,
                                "reasons": base_reasons + (["missing_or_invalid_p2_fields"] if continuity_missing else [])})
            if continuity is not None and continuity <= 0.35:
                items.append({
                    **common, "type": "LOW_PHYSICAL_CONTINUITY",
                    "value": continuity,
                    "physical_continuity_probability": continuity,
                    "physical_continuity_failure_probability": failure,
                    **continuity_fields,
                    "severity": _severity(failure, 0.65, 0.85),
                    "severity_basis": "physical_continuity_failure_probability",
                    "status": continuity_status,
                    "status_reasons": base_reasons + (["missing_or_invalid_p2_fields"] if continuity_missing else []),
                })

    for record in items:
        key = (record["piste_id"], record["horizon"], record["type"])
        if key in seen:
            raise ValueError(f"duplicate logical alert key: {key}")
        seen.add(key)
    items.sort(key=lambda item: (
        item["piste_id"], horizon_order[item["horizon"]], item["type"]
    ))
    evaluations.sort(key=lambda item: (
        item["piste_id"], horizon_order[item["horizon"]], item["type"]
    ))
    return items, evaluations


@app.get("/api/alerts")
async def alerts(
    resort: str = Query(pattern="^(formigal|panticosa)$"),
    mode: str | None = Query(default=None, pattern="^(demo|open_meteo|public)$"),
    cycle_id: uuid.UUID | None = Query(default=None),
):
    selected_mode = mode or MODE
    weather_bundle, snow_report = await asyncio.gather(
        _weather_for_request(resort, selected_mode, cycle_id), _snow_report_safe(),
    )
    weather = weather_bundle["data"]
    source_evidence = await load_source_evidence(resort)
    pistes_for_resort = [p for p in PISTES if p.resort == resort]
    results = await asyncio.gather(*(
        _result(p, weather, None)
        for p in pistes_for_resort
    ))
    normalized = build_normalized_observations(resort, weather_bundle, snow_report)
    await persist_predictions(list(zip(pistes_for_resort, results)), selected_mode, normalized, weather_snapshot_sha256=weather_bundle.get("metadata", {}).get("snapshot_sha256"), provider=weather_bundle.get("metadata", {}).get("source"))
    snow_observations = {
        piste.id: sector_observation(snow_report, piste.resort, piste.sector)
        for piste in pistes_for_resort
    }
    items, evaluations = _build_alert_contract(
        pistes_for_resort, results, weather_bundle["metadata"], snow_report,
        snow_observations,
    )
    return {
        "mode": selected_mode,
        "model_version": MODEL_VERSION,
        "count": len(items),
        "total_alert_records": len(items),
        "affected_pistes": len({item["piste_id"] for item in items}),
        "high_severity_records": sum(1 for item in items if item["severity"] == "high"),
        "items": items,
        "evaluations": evaluations,
        "piste_predictions": [
            {"piste_id": piste.id, "horizons": result.get("horizons", {})}
            for piste, result in zip(pistes_for_resort, results)
        ],
        "snow_observation_status": snow_report.get("status"),
        "source_evidence": source_evidence,
        "weather_provenance": weather_bundle["metadata"],
        "weather_snapshot_id": weather_bundle["metadata"].get("snapshot_id"),
        "weather_snapshot": weather_bundle["metadata"],
        "snow_report_provenance": {
            "source": snow_report.get("source", "aramon_public_daily_snow_report"),
            "report_issued_at": snow_report.get("report_issued_at"),
            "freshness": snow_report.get("freshness"),
            "is_live": snow_report.get("is_live", False),
            "stale": snow_report.get("stale", False),
            "served_from_cache": snow_report.get("served_from_cache", False),
        },
        "notice": "Model-derived screening alerts only; not official station alerts.",
    }




async def _prediction_history_payload(
    resort: str,
    start_date: date | None,
    end_date: date | None,
    limit: int,
    offset: int,
) -> dict:
    if start_date is not None and end_date is not None and start_date > end_date:
        raise HTTPException(status_code=422, detail="history_date_range_inverted")
    result = await load_prediction_history(
        resort, start_date=start_date, end_date=end_date, limit=limit, offset=offset,
    )
    if result.get("status") != "OK":
        raise HTTPException(status_code=503, detail=result.get("reason", "prediction_history_unavailable"))
    return result


@app.get("/api/history")
async def prediction_history(
    resort: str = Query(pattern="^(formigal|panticosa)$"),
    start_date: date | None = Query(default=None, alias="from"),
    end_date: date | None = Query(default=None, alias="to"),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0, le=1_000_000),
):
    return await _prediction_history_payload(resort, start_date, end_date, limit, offset)


def _history_csv_content(items: list[dict]) -> str:
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow([
        "prediction_id", "run_id", "resort", "piste_id", "piste", "sector",
        "valid_at_utc", "horizon_hours", "swe_p10_mm", "swe_p50_mm", "swe_p90_mm",
        "continuity_probability", "ros_risk_index", "operational_status",
        "provider", "model_version", "mode", "weather_snapshot_sha256",
        "weather_snapshot_id", "weather_source", "weather_fetched_at_utc",
        "weather_provenance_status",
    ])
    for item in items:
        snapshot = item.get("weather_snapshot") or {}
        swe = item.get("swe_mm") or {}
        writer.writerow([
            item.get("prediction_id"), item.get("run_id"), item.get("resort"),
            item.get("piste_id"), item.get("piste"), item.get("sector"),
            item.get("valid_at"), item.get("horizon_hours"),
            swe.get("p10"), swe.get("p50"), swe.get("p90"),
            item.get("continuity_probability"), item.get("ros_risk_index"),
            item.get("operational_status"), item.get("provider"),
            item.get("model_version"), item.get("mode"), snapshot.get("sha256"),
            snapshot.get("snapshot_id"), snapshot.get("source"),
            snapshot.get("fetched_at"), snapshot.get("provenance_status"),
        ])
    return "\ufeff" + output.getvalue()


@app.get("/api/history/export.csv")
async def prediction_history_csv(
    resort: str = Query(pattern="^(formigal|panticosa)$"),
    start_date: date | None = Query(default=None, alias="from"),
    end_date: date | None = Query(default=None, alias="to"),
    limit: int = Query(default=500, ge=1, le=500),
    offset: int = Query(default=0, ge=0, le=1_000_000),
):
    result = await _prediction_history_payload(resort, start_date, end_date, limit, offset)
    return Response(
        content=_history_csv_content(result["items"]),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="nieve-history-{resort}.csv"',
            "Cache-Control": "no-store",
        },
    )


@app.get("/api/history/export.pdf")
async def prediction_history_pdf(
    resort: str = Query(pattern="^(formigal|panticosa)$"),
    start_date: date | None = Query(default=None, alias="from"),
    end_date: date | None = Query(default=None, alias="to"),
    limit: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0, le=1_000_000),
):
    result = await _prediction_history_payload(resort, start_date, end_date, limit, offset)
    from xml.sax.saxutils import escape
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer, pagesize=landscape(A4), rightMargin=10 * mm,
        leftMargin=10 * mm, topMargin=10 * mm, bottomMargin=10 * mm,
    )
    styles = getSampleStyleSheet()
    story = [
        Paragraph(f"NIEVE · Historial de predicciones · {escape(resort.title())}", styles["Title"]),
        Paragraph(
            "Registros persistidos con procedencia del snapshot meteorológico cuando está disponible. "
            "Las variables son salidas modeladas; no son observaciones de pista ni decisiones de apertura o seguridad.",
            styles["BodyText"],
        ),
        Spacer(1, 5 * mm),
    ]
    table_data = [[
        "Pista", "Sector", "Horizonte", "SWE P10/P50/P90 (mm)",
        "Continuidad", "ROS", "Proveedor", "Snapshot",
    ]]
    for item in result["items"]:
        swe = item.get("swe_mm") or {}
        snapshot = item.get("weather_snapshot") or {}
        values = [
            item.get("piste"), item.get("sector"), f'{item.get("horizon_hours")} h',
            "/".join("" if swe.get(key) is None else str(round(swe[key], 2)) for key in ("p10", "p50", "p90")),
            "" if item.get("continuity_probability") is None else str(round(item["continuity_probability"], 3)),
            "" if item.get("ros_risk_index") is None else str(round(item["ros_risk_index"], 3)),
            item.get("provider"), snapshot.get("snapshot_id") or "N/V",
        ]
        table_data.append([Paragraph(escape(str(value or "")), styles["BodyText"]) for value in values])
    if len(table_data) == 1:
        story.append(Paragraph("No hay registros para los filtros seleccionados.", styles["BodyText"]))
    else:
        table = Table(table_data, repeatRows=1, colWidths=[35*mm, 30*mm, 18*mm, 43*mm, 25*mm, 18*mm, 38*mm, 30*mm])
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8eef2")),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#9aa8b2")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("FONTSIZE", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(table)
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph(
        f"Total de registros coincidentes: {result['pagination']['total']}. "
        "La dispersión del ensemble no equivale a un intervalo predictivo calibrado.",
        styles["BodyText"],
    ))
    document.build(story)
    return Response(
        content=buffer.getvalue(),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="nieve-history-{resort}.pdf"',
            "Cache-Control": "no-store",
        },
    )


@app.get("/api/snapshot")
async def snapshot(resort: str = Query(default="formigal", pattern="^(formigal|panticosa)$")):
    """Read the latest persisted weather capture; never triggers ingestion or writes."""
    coordinates = RESORTS.get(resort)
    if coordinates is None:
        return {
            "status": "EMPTY", "station": resort, "generated_at": None,
            "horizons": [], "source": None,
            "reason": "Panticosa sin cobertura meteorológica configurada",
        }
    comparison = await latest_weather_capture_comparison(*coordinates)
    current = comparison.get("current")
    if current is None:
        captures = comparison.get("captures") or []
        current = captures[0] if captures else None
    if current:
        return {
            "status": "SUCCESS", "station": resort,
            "generated_at": current.get("ingested_at") or current.get("fetched_at"),
            "snapshot_at": current.get("snapshot_at"),
            "snapshot_sha256": current.get("snapshot_sha256"),
            "capture_id": current.get("capture_id"),
            "source": current.get("source"),
            "provenance_status": current.get("provenance_status"),
            "synthetic": current.get("synthetic"),
            "stale": current.get("stale"),
            "hour_count": current.get("hour_count"),
            "horizons": [],
            "reason": None,
        }
    status = "ERROR" if comparison.get("status") == "unavailable" else "EMPTY"
    return {
        "status": status, "station": resort, "generated_at": None,
        "horizons": [], "source": None,
        "reason": comparison.get("reason") or (
            "No existe ninguna captura meteorológica persistida para esta estación."
        ),
    }


@app.get("/api/captures/comparison")
async def captures_comparison(resort: str = Query(default="formigal", pattern="^(formigal|panticosa)$")):
    """Compare the latest two persisted captures for one resort; read-only."""
    coordinates = RESORTS.get(resort)
    if coordinates is None:
        return {"status": "unavailable", "reason": "panticosa_weather_coverage_not_configured"}
    return await latest_weather_capture_comparison(*coordinates)


@app.get("/")
def index():
    return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))


app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")
