from __future__ import annotations

import asyncio
import json
import logging
import math
import os
import shutil
import time
import secrets
import uuid
import xml.etree.ElementTree as ET
from collections import defaultdict
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any

import httpx
from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse

LOG = logging.getLogger("nieve.free_mvp")
ROOT = Path(__file__).resolve().parent
DATA_ROOT = Path(os.getenv("SNAPSHOT_DIR", "/app/data/raw"))
CURRENT_DIR = DATA_ROOT / "current"
HISTORY_DIR = DATA_ROOT / "snapshots"
USER_AGENT = os.getenv("NIEVE_USER_AGENT", "NIEVE-MVP/1.0 (+https://github.com/aramonnieve/NIEVE/issues)")
REFRESH_TOKEN = os.getenv("NIEVE_REFRESH_TOKEN", "").strip()
REFRESH_INTERVAL_SECONDS = 6 * 60 * 60
MAX_MODEL_AGE_SECONDS = 8 * 60 * 60
MAX_MODEL_AGE_MINUTES = MAX_MODEL_AGE_SECONDS // 60
MAX_SNAPSHOT_COUNT = 168
METNO_URL = "https://api.met.no/weatherapi/locationforecast/2.0/compact"
OPENTOPO_URL = "https://api.opentopodata.org/v1/srtm90m"
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
OVERPASS_URL = "https://overpass-api.de/api/interpreter"
OSM_MAP_URL = "https://api.openstreetmap.org/api/0.6/map"
OSM_MAP_BBOXES = {"Formigal": "-0.420,42.740,-0.330,42.800", "Panticosa": "-0.295,42.690,-0.255,42.720"}
CONTRACTS = ("conditions", "forecast", "map", "history", "alerts", "comparison", "planner", "reliability")
AREAS = {
    "Formigal": {"latitude": 42.7771, "longitude": -0.3593, "elevation_m": 1800, "elevation_source": "operator_supplied_forecast_point", "coordinate_source": "user_supplied"},
    "Panticosa": {"latitude": 42.7044, "longitude": -0.2753, "coordinate_source": "existing_repo_configuration_not_independently_verified"},
}
BLOCKED_SOURCES = [
    {
        "id": "formigal_weather",
        "name": "Formigal Weather · multimodel portal",
        "status": "blocked",
        "last_ok": None,
        "freshness_minutes": None,
        "license_status": "PORTAL_CLAIM_CC_BY_4_0; UPSTREAM_API_TERMS_AND_REDISTRIBUTION_RIGHTS_UNVERIFIED",
        "source_url": "https://formigal-weather.onrender.com/",
        "reason": "The portal's CC BY 4.0 data claim does not independently establish the upstream hosted API plan or commercial redistribution rights; excluded from decision calculations until verified.",
    },
    {"id": "aemet", "name": "AEMET", "status": "blocked", "last_ok": None, "freshness_minutes": None, "license_status": "NOT_INGESTED; license not assessed", "reason": "The official AEMET CAP feed adapter is not integrated in this free MVP."},
    {"id": "saih", "name": "SAIH", "status": "blocked", "last_ok": None, "freshness_minutes": None, "license_status": "NOT_INGESTED; license and feed authorization not assessed", "reason": "No authorised feed or credentials configured."},
    {"id": "sentinel", "name": "Sentinel", "status": "blocked", "last_ok": None, "freshness_minutes": None, "license_status": "NOT_INGESTED; product access and license not assessed", "reason": "No imagery ingestion credentials/product gate configured."},
    {"id": "ecmwf", "name": "ECMWF", "status": "blocked", "last_ok": None, "freshness_minutes": None, "license_status": "NOT_INGESTED; no direct data ingestion", "reason": "No direct Open Data ingestion adapter configured in this MVP."},
    {"id": "open_meteo", "name": "Open-Meteo", "status": "blocked", "last_ok": None, "freshness_minutes": None, "license_status": "DATA_CC_BY_4_0; FREE_HOSTED_API_NONCOMMERCIAL_ONLY", "reason": "Hosted free API is non-commercial only; commercial-use rights are not established."},
]
_refresh_lock = asyncio.Lock()
_geocode_lock = asyncio.Lock()
_last_geocode_at = 0.0
_background_task: asyncio.Task | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _background_task
    try:
        await asyncio.wait_for(refresh_all(), timeout=55)
    except Exception as exc:
        LOG.error("initial_refresh_failed: %s", exc)
    _background_task = asyncio.create_task(refresh_loop())
    try:
        yield
    finally:
        if _background_task:
            _background_task.cancel()
            try:
                await _background_task
            except asyncio.CancelledError:
                pass
            _background_task = None


app = FastAPI(
    title="NIEVE · Free MVP",
    version="0.1.0",
    docs_url=None,
    redoc_url=None,
    lifespan=lifespan,
)


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

def classify_source_status(record: dict[str, Any], now: datetime | None = None) -> dict[str, Any]:
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    raw = str(record.get("state") or record.get("status") or "").upper()
    freshness = int(record.get("freshness_minutes") or MAX_MODEL_AGE_MINUTES)
    last_ok = record.get("source_updated_at") or record.get("model_updated_at") or record.get("retrieved_at") or record.get("last_ok")
    reason = record.get("reason")
    if raw == "BLOCKED":
        status = "blocked"
    elif raw == "DISABLED":
        status = "disabled"
    elif raw not in {"AVAILABLE", "LIVE", "READY", "STALE"}:
        status = "error"
        reason = reason or "The last provider request failed or returned incomplete data."
    else:
        try:
            stamp = datetime.fromisoformat(str(last_ok).replace("Z", "+00:00"))
            if stamp.tzinfo is None:
                raise ValueError("timestamp_without_timezone")
            age = (now - stamp.astimezone(timezone.utc)).total_seconds() / 60
            if age < 0:
                status, reason = "error", reason or "Provider timestamp is in the future."
            elif age >= freshness or raw == "STALE":
                status, reason = "stale", reason or "Last successful response is outside the freshness window."
            else:
                status = "available"
        except (TypeError, ValueError):
            status, reason = "error", reason or "No valid last successful response timestamp."
    return {
        "id": record["id"],
        "name": record.get("name", record["id"]),
        "status": status,
        "last_ok": last_ok,
        "freshness_minutes": freshness if status not in {"blocked", "disabled"} else None,
        "reason": reason,
        "source_url": record.get("source_url"),
        "license": record.get("license"),
        "license_status": record.get("license_status"),
        "license_url": record.get("license_url"),
        "attribution": record.get("attribution"),
        "terms_url": record.get("terms_url"),
        "terms_acceptance_required": record.get("terms_acceptance_required"),
        "terms_accepted": record.get("terms_accepted"),
        "usage_policy_url": record.get("usage_policy_url"),
    }


def build_reliability_contract(
    active_records: list[dict[str, Any]],
    forecast_rows: int,
    forecast_last_ok: str | None,
    generated_at: str,
    now: datetime | None = None,
    area_row_counts: dict[str, int] | None = None,
    area_horizons: dict[str, int] | None = None,
    area_variable_counts: dict[str, dict[str, int]] | None = None,
    optional_variable_counts: dict[str, dict[str, int]] | None = None,
) -> dict[str, Any]:
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    source_status = [classify_source_status(item, now) for item in active_records]
    source_status.extend(dict(item) for item in BLOCKED_SOURCES)
    active = [item for item in source_status if item["status"] in {"available", "stale", "error"}]

    resort_feeds = [
        item for item in source_status
        if str(item["id"]).lower().startswith("met_norway_")
    ]
    legacy_aggregate = [
        item for item in source_status
        if str(item["id"]).upper() == "MET_NORWAY"
    ]
    required_feeds = resort_feeds or legacy_aggregate

    try:
        stamp = datetime.fromisoformat(str(forecast_last_ok).replace("Z", "+00:00"))
        if stamp.tzinfo is None:
            raise ValueError("timestamp_without_timezone")
        forecast_age = (now - stamp.astimezone(timezone.utc)).total_seconds() / 60
    except (TypeError, ValueError):
        forecast_age = None

    per_area_rows = {
        area: int((area_row_counts or {}).get(area, 0) or 0)
        for area in AREAS
    }
    per_area_days = {
        area: int((area_horizons or {}).get(area, 0) or 0)
        for area in AREAS
    }
    required_variables = {
        "temperature_c": 24,
        "relative_humidity_pct": 24,
        "wind_speed_kmh": 24,
        "wet_bulb_c": 24,
        "precipitation_mm": 12,
    }
    optional_variables = {"wind_gust_kmh": 24}
    per_area_variable_counts = {
        area: {
            key: int(((area_variable_counts or {}).get(area, {}) or {}).get(key, 0) or 0)
            for key in required_variables
        }
        for area in AREAS
    }
    per_area_optional_variable_counts = {
        area: {
            key: int(((optional_variable_counts or {}).get(area, {}) or {}).get(key, 0) or 0)
            for key in optional_variables
        }
        for area in AREAS
    }
    area_coverage_ok = all(
        per_area_rows[area] >= 24 and per_area_days[area] >= 7
        and all(per_area_variable_counts[area][key] >= minimum for key, minimum in required_variables.items())
        for area in AREAS
    )
    if (
        forecast_rows <= 0
        or forecast_age is None
        or forecast_age < 0
        or forecast_rows < 48
        or forecast_rows != sum(per_area_rows.values())
        or (not resort_feeds and not legacy_aggregate)
        or (resort_feeds and len(resort_feeds) < 2)
        or not area_coverage_ok
    ):
        forecast_status = "error"
        forecast_reason = (
            "Forecast requires at least 100 rows, both resort feeds, 24 rows and 7 forecast days per resort, "
            "plus 24 usable values for temperature, humidity, wind speed and wet-bulb, "
            "and 12 precipitation intervals per resort. Wind gust is optional and its absence disables wind screening alerts."
        )
    elif any(item["status"] == "stale" for item in required_feeds) or forecast_age >= MAX_MODEL_AGE_MINUTES:
        forecast_status = "stale"
        forecast_reason = "At least one resort feed is stale or its model run is older than 8 hours."
    elif any(item["status"] in {"blocked", "disabled", "unknown"} for item in required_feeds):
        forecast_status = "error"
        forecast_reason = "At least one resort feed is blocked, disabled or has unknown provenance."
    elif any(item["status"] == "error" for item in required_feeds):
        forecast_status = "partial"
        forecast_reason = "The latest retrieval failed for at least one resort; its fresh last-good model remains available with the retrieval error disclosed."
    else:
        forecast_status = "available"
        forecast_reason = None

    states = [item["status"] for item in source_status]
    overall = "AVAILABLE" if all(value == "available" for value in states) and forecast_status == "available" else "PARTIAL"
    return {
        "schema_version": "1.0",
        "generated_at": generated_at,
        "status": overall,
        "sources": active,
        "blocked_sources": [dict(item) for item in BLOCKED_SOURCES],
        "source_status": source_status,
        "forecast": {
            "status": forecast_status,
            "rows": forecast_rows,
            "area_row_counts": per_area_rows,
            "area_horizons_days": per_area_days,
            "area_variable_counts": per_area_variable_counts,
            "required_variable_counts": required_variables,
            "optional_variable_counts": per_area_optional_variable_counts,
            "optional_variables": optional_variables,
            "last_ok": forecast_last_ok,
            "age_minutes": round(forecast_age, 2) if forecast_age is not None else None,
            "freshness_minutes": MAX_MODEL_AGE_MINUTES,
            "reason": forecast_reason,
        },
        "reason": "Blocked sources are separated from connected sources and are not calculation inputs.",
    }



def finite(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def saturation_vapour_pressure_hpa(temperature_c: float) -> float:
    return 6.1121 * math.exp(
        (18.678 - temperature_c / 234.5) * (temperature_c / (257.14 + temperature_c))
    )


def pressure_at_altitude_hpa(sea_level_pressure_hpa: float | None, altitude_m: float | None) -> float | None:
    pressure = finite(sea_level_pressure_hpa)
    altitude = finite(altitude_m)
    if pressure is None or altitude is None or not (800 <= pressure <= 1100 and 0 <= altitude <= 5000):
        return None
    base = 1 - 2.25577e-5 * altitude
    if base <= 0:
        return None
    return pressure * base ** 5.25588


def wet_bulb_c(
    temperature: float | None,
    humidity: float | None,
    pressure_hpa: float | None,
) -> float | None:
    t, rh, pressure = finite(temperature), finite(humidity), finite(pressure_hpa)
    if t is None or rh is None or pressure is None:
        return None
    if not (-20 <= t <= 50 and 5 <= rh <= 99 and 400 <= pressure <= 1100):
        return None
    actual_vapour = (rh / 100.0) * saturation_vapour_pressure_hpa(t)
    low, high = max(-60.0, t - 40.0), t
    for _ in range(64):
        midpoint = (low + high) / 2.0
        psychrometric_vapour = (
            saturation_vapour_pressure_hpa(midpoint)
            - 0.00066 * (1.0 + 0.00115 * midpoint) * pressure * (t - midpoint)
        )
        if psychrometric_vapour > actual_vapour:
            high = midpoint
        else:
            low = midpoint
    return round((low + high) / 2.0, 3)


def parse_metno(payload: dict[str, Any], *, altitude_m: float | None = None) -> list[dict[str, Any]]:
    series = payload.get("properties", {}).get("timeseries")
    if not isinstance(series, list):
        raise ValueError("MET Norway response has no properties.timeseries")
    rows: list[dict[str, Any]] = []
    for item in series:
        if not isinstance(item, dict) or not isinstance(item.get("data"), dict):
            continue
        data = item["data"]
        details = data.get("instant", {}).get("details", {})
        period_key = next((key for key in ("next_1_hours", "next_6_hours", "next_12_hours") if isinstance(data.get(key), dict)), None)
        period = data.get(period_key, {}) if period_key else {}
        period_details = period.get("details", {}) if isinstance(period, dict) else {}
        summary = period.get("summary", {}) if isinstance(period, dict) else {}
        temp = finite(details.get("air_temperature"))
        humidity = finite(details.get("relative_humidity"))
        sea_level_pressure = finite(details.get("air_pressure_at_sea_level"))
        wind_ms = finite(details.get("wind_speed"))
        gust_ms = finite(details.get("wind_speed_of_gust"))
        wind_direction = finite(details.get("wind_from_direction"))
        precip = finite(period_details.get("precipitation_amount"))
        try:
            valid_at = datetime.fromisoformat(str(item["time"]).replace("Z", "+00:00"))
            if valid_at.tzinfo is None or valid_at.utcoffset() is None:
                continue
            valid_at = valid_at.astimezone(timezone.utc)
        except (KeyError, TypeError, ValueError):
            continue
        rows.append({
            "valid_at": valid_at.isoformat().replace("+00:00", "Z"),
            "temperature_c": temp,
            "relative_humidity_pct": humidity,
            "air_pressure_at_sea_level_hpa": sea_level_pressure,
            "pressure_at_altitude_estimated_hpa": pressure_at_altitude_hpa(sea_level_pressure, altitude_m),
            "wet_bulb_c": wet_bulb_c(temp, humidity, pressure_at_altitude_hpa(sea_level_pressure, altitude_m)),
            "wind_speed_kmh": wind_ms * 3.6 if wind_ms is not None else None,
            "wind_gust_kmh": gust_ms * 3.6 if gust_ms is not None else None,
            "wind_direction_deg": wind_direction if wind_direction is not None and 0 <= wind_direction <= 360 else None,
            "precipitation_mm": precip,
            "precipitation_period_hours": {"next_1_hours": 1, "next_6_hours": 6, "next_12_hours": 12}.get(period_key),
            "cloud_area_fraction_pct": finite(details.get("cloud_area_fraction")),
            "symbol_code": summary.get("symbol_code") if isinstance(summary, dict) else None,
            "snow_depth_cm": None,
            "snowfall_cm": None,
            "data_type": "forecast_not_observation",
        })
    rows.sort(key=lambda row: row["valid_at"])
    if not rows:
        raise ValueError("MET Norway response contains zero usable forecast rows")
    return rows


def _http_date_iso(value: str | None) -> str | None:
    if not value:
        return None
    try:
        parsed = parsedate_to_datetime(value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    except (TypeError, ValueError, OverflowError):
        return None


async def get_json(
    client: httpx.AsyncClient,
    url: str,
    *,
    params: dict | None = None,
    if_modified_since: str | None = None,
) -> tuple[dict | None, str, dict[str, str], bool]:
    last_error = "request_failed"
    request_headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if if_modified_since:
        request_headers["If-Modified-Since"] = if_modified_since
    for attempt in range(3):
        try:
            response = await client.get(url, params=params, headers=request_headers)
            response_headers = {str(key).lower(): str(value) for key, value in response.headers.items()}
            if response.status_code == 429:
                raise RuntimeError("HTTP_429_RATE_LIMITED; stop requests and respect provider throttling")
            if response.status_code == 203:
                raise RuntimeError("HTTP_203_PRODUCT_DEPRECATED")
            if response.status_code == 304:
                return None, now_utc(), response_headers, True
            if 400 <= response.status_code < 500:
                raise RuntimeError(f"HTTP_{response.status_code}; client errors are not retried")
            if response.status_code >= 500:
                last_error = f"HTTP_{response.status_code}"
                if attempt < 2:
                    await asyncio.sleep(1.0 * (attempt + 1))
                continue
            response.raise_for_status()
            value = response.json()
            if not isinstance(value, dict):
                raise ValueError("JSON root is not an object")
            return value, now_utc(), response_headers, False
        except (httpx.HTTPError, ValueError, json.JSONDecodeError) as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            if attempt < 2:
                await asyncio.sleep(0.5 * (attempt + 1))
    raise RuntimeError(last_error)


def metno_terms_accepted() -> bool:
    return os.getenv("METNO_TERMS_ACCEPTED", "").strip().lower() in {"1", "true", "yes", "on"}


def _forecast_cache_matches_request(cached: dict[str, Any], area: str) -> bool:
    requested = cached.get("requested_point")
    if not isinstance(requested, dict):
        return False
    coords = AREAS[area]
    try:
        if abs(float(requested.get("latitude")) - coords["latitude"]) > 0.001:
            return False
        if abs(float(requested.get("longitude")) - coords["longitude"]) > 0.001:
            return False
        expected_altitude = coords.get("elevation_m")
        if expected_altitude is not None:
            return abs(float(requested.get("altitude_m")) - float(expected_altitude)) <= 1
        return requested.get("altitude_source") == "MET Norway model grid elevation"
    except (TypeError, ValueError):
        return False


async def fetch_metno(
    client: httpx.AsyncClient,
    area: str,
    *,
    cached_bundle: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if not metno_terms_accepted():
        raise RuntimeError("METNO_TERMS_ACCEPTANCE_REQUIRED: an authorized human must accept MET Norway Terms of Service before API use")
    coords = AREAS[area]
    requested_altitude = finite(coords.get("elevation_m"))
    request_params = {
        "lat": round(coords["latitude"], 4),
        "lon": round(coords["longitude"], 4),
    }
    if requested_altitude is not None:
        request_params["altitude"] = int(round(requested_altitude))
    payload, retrieved_at, response_headers, not_modified = await get_json(
        client, METNO_URL,
        params=request_params,
        if_modified_since=(cached_bundle or {}).get("last_modified"),
    )
    if not_modified:
        if not isinstance(cached_bundle, dict) or not _forecast_cache_matches_request(cached_bundle, area):
            raise ValueError(f"{area}: provider returned 304 without a compatible cached forecast")
        cached = dict(cached_bundle)
        raw_model_updated = cached.get("model_updated_at")
        if not isinstance(raw_model_updated, str):
            raise ValueError(f"{area}: cached MET Norway model timestamp is missing")
        model_updated = datetime.fromisoformat(raw_model_updated.replace("Z", "+00:00"))
        if model_updated.tzinfo is None or model_updated.utcoffset() is None:
            raise ValueError(f"{area}: cached MET Norway model timestamp has no timezone")
        age_seconds = (datetime.now(timezone.utc) - model_updated.astimezone(timezone.utc)).total_seconds()
        cached["retrieved_at"] = retrieved_at
        cached["expires_at"] = _http_date_iso(response_headers.get("expires")) or cached.get("expires_at")
        cached["last_modified"] = response_headers.get("last-modified") or cached.get("last_modified")
        cached["freshness"] = "ERROR" if age_seconds < 0 else ("STALE" if age_seconds >= 8 * 60 * 60 else "LIVE")
        return cached
    if not isinstance(payload, dict):
        raise ValueError(f"{area}: MET Norway response body is missing")
    meta = payload.get("properties", {}).get("meta", {})
    updated_raw = meta.get("updated_at") if isinstance(meta, dict) else None
    if not isinstance(updated_raw, str) or not updated_raw.strip():
        raise ValueError(f"{area}: MET Norway model updated_at is missing")
    try:
        model_updated = datetime.fromisoformat(updated_raw.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{area}: MET Norway model updated_at is invalid") from exc
    if model_updated.tzinfo is None or model_updated.utcoffset() is None:
        raise ValueError(f"{area}: MET Norway model updated_at has no timezone")
    model_updated = model_updated.astimezone(timezone.utc)
    units = meta.get("units") if isinstance(meta, dict) else None
    expected_units = {
        "air_temperature": "celsius",
        "relative_humidity": "%",
        "wind_speed": "m/s",
        "precipitation_amount": "mm",
        "air_pressure_at_sea_level": "hPa",
        "cloud_area_fraction": "%",
    }
    if not isinstance(units, dict):
        raise ValueError(f"{area}: MET Norway units metadata is missing")
    unit_errors = {
        key: {"expected": unit, "actual": units.get(key)}
        for key, unit in expected_units.items()
        if units.get(key) != unit
    }
    optional_units = {"wind_speed_of_gust": "m/s"}
    unit_errors.update({
        key: {"expected": unit, "actual": units.get(key)}
        for key, unit in optional_units.items()
        if key in units and units.get(key) != unit
    })
    if unit_errors:
        raise ValueError(f"{area}: MET Norway units contract mismatch: {json.dumps(unit_errors)}")
    geometry = payload.get("geometry", {})
    grid = geometry.get("coordinates") if isinstance(geometry, dict) else None
    if not isinstance(grid, list) or len(grid) < 3:
        raise ValueError(f"{area}: MET Norway model grid point is missing")
    grid_lon, grid_lat, grid_alt = (finite(value) for value in grid[:3])
    if (
        grid_lon is None or grid_lat is None or grid_alt is None
        or not -180 <= grid_lon <= 180 or not -90 <= grid_lat <= 90
        or not -500 <= grid_alt <= 9000
        or abs(grid_lon - coords["longitude"]) > 0.15
        or abs(grid_lat - coords["latitude"]) > 0.15
    ):
        raise ValueError(f"{area}: MET Norway model grid point is invalid or outside the resort area")
    now = datetime.now(timezone.utc)
    model_age_seconds = (now - model_updated).total_seconds()
    if model_age_seconds < 0:
        raise ValueError(f"{area}: MET Norway model updated_at is in the future")
    if model_age_seconds >= MAX_MODEL_AGE_SECONDS:
        raise ValueError(f"{area}: MET Norway model run is older than 8 hours")
    effective_altitude = requested_altitude if requested_altitude is not None else grid_alt
    rows = parse_metno(payload, altitude_m=effective_altitude)
    valid_times = [datetime.fromisoformat(row["valid_at"].replace("Z", "+00:00")) for row in rows]
    now = datetime.now(timezone.utc)
    first_valid, last_valid = min(valid_times), max(valid_times)
    if first_valid < now - timedelta(hours=2):
        raise ValueError(f"{area}: first forecast timestamp is more than two hours old")
    future_hours = (last_valid - now).total_seconds() / 3600
    if future_hours < 168:
        raise ValueError(f"{area}: MET Norway future forecast coverage is only {future_hours:.1f} hours; minimum is 168")
    days = int(future_hours // 24)
    return {
        "rows": rows,
        "retrieved_at": retrieved_at,
        "model_updated_at": model_updated.isoformat().replace("+00:00", "Z"),
        "expires_at": _http_date_iso(response_headers.get("expires")),
        "last_modified": response_headers.get("last-modified"),
        "cache_control": response_headers.get("cache-control"),
        "model_grid_point": {"longitude": grid_lon, "latitude": grid_lat, "altitude_m": grid_alt},
        "requested_point": {
            "longitude": coords["longitude"],
            "latitude": coords["latitude"],
            "altitude_m": effective_altitude,
            "altitude_source": coords.get("elevation_source") or "MET Norway model grid elevation",
            "coordinate_source": coords.get("coordinate_source") or "existing_repo_configuration_not_independently_verified",
        },
        "source": "MET Norway Locationforecast 2.0",
        "model_basis": "Global high-resolution ECMWF forecast model for locations outside the Nordic region",
        "source_url": METNO_URL,
        "horizon_days": days,
        "freshness": "LIVE",
    }


async def fetch_elevations(client: httpx.AsyncClient) -> tuple[dict[str, Any], str | None]:
    locations = "|".join(f'{v["latitude"]},{v["longitude"]}' for v in AREAS.values())
    try:
        payload, retrieved, _headers, not_modified = await get_json(client, OPENTOPO_URL, params={"locations": locations})
        if not_modified or not isinstance(payload, dict):
            raise ValueError("OpenTopoData returned an unexpected conditional response")
        results = payload.get("results", [])
        values = {}
        for area, item in zip(AREAS, results):
            values[area] = finite(item.get("elevation")) if isinstance(item, dict) else None
        if len(values) != len(AREAS):
            raise ValueError("OpenTopoData did not return both resort elevations")
        return {"status": "AVAILABLE", "source": "OpenTopoData SRTM90m", "source_url": OPENTOPO_URL, "retrieved_at": retrieved, "elevation_m": values, "daily_limit": 100}, None
    except Exception as exc:
        return {"status": "PARTIAL", "source": "OpenTopoData SRTM90m", "source_url": OPENTOPO_URL, "retrieved_at": now_utc(), "elevation_m": {area: None for area in AREAS}, "reason": str(exc), "daily_limit": 100}, str(exc)


def parse_osm_map_xml(content: bytes, area: str) -> list[dict[str, Any]]:
    """Convert a bounded OSM API map response into piste/aerialway GeoJSON features."""
    root = ET.fromstring(content)
    nodes: dict[str, tuple[float, float]] = {}
    for node in root.findall("node"):
        try:
            nodes[str(node.attrib["id"])] = (float(node.attrib["lon"]), float(node.attrib["lat"]))
        except (KeyError, TypeError, ValueError):
            continue
    features = []
    for way in root.findall("way"):
        tags = {tag.attrib.get("k"): tag.attrib.get("v") for tag in way.findall("tag")}
        if "piste:type" not in tags and "aerialway" not in tags:
            continue
        coords = [list(nodes[nd.attrib["ref"]]) for nd in way.findall("nd") if nd.attrib.get("ref") in nodes]
        if len(coords) < 2:
            continue
        features.append({
            "type": "Feature",
            "id": f"osm-way-{way.attrib.get('id')}",
            "geometry": {"type": "LineString", "coordinates": coords},
            "properties": {
                "name": tags.get("name"),
                "piste_type": tags.get("piste:type"),
                "aerialway": tags.get("aerialway"),
                "resort": area,
                "source": "OpenStreetMap API map",
            },
        })
    return features


async def fetch_osm_map_fallback(client: httpx.AsyncClient, overpass_error: str) -> tuple[dict[str, Any], str | None]:
    features: list[dict[str, Any]] = []
    area_counts: dict[str, int] = {}
    errors: dict[str, str] = {}
    for index, (area, bbox) in enumerate(OSM_MAP_BBOXES.items()):
        if index:
            await asyncio.sleep(1.0)
        try:
            response = await client.get(
                OSM_MAP_URL,
                params={"bbox": bbox},
                headers={"User-Agent": USER_AGENT, "Accept": "application/xml"},
            )
            response.raise_for_status()
            area_features = parse_osm_map_xml(response.content, area)
            area_counts[area] = len(area_features)
            features.extend(area_features)
        except Exception as exc:
            errors[area] = f"{type(exc).__name__}: {exc}"
            area_counts[area] = 0
    covered = [area for area, count in area_counts.items() if count > 0]
    reason = None
    status = "AVAILABLE" if len(covered) == len(AREAS) else "PARTIAL"
    if not features:
        reason = "Overpass unavailable and bounded OpenStreetMap API fallback returned no piste/aerialway geometries."
        if errors:
            reason += " " + json.dumps(errors, ensure_ascii=False)
    elif status == "PARTIAL":
        reason = "OpenStreetMap API fallback returned geometries for " + ", ".join(covered) + " only."
    result = {
        "status": status,
        "source": "OpenStreetMap API map fallback",
        "source_url": OSM_MAP_URL,
        "retrieved_at": now_utc(),
        "features": features[:250],
        "feature_count": len(features),
        "feature_counts_by_area": area_counts,
        "fallback_source": "OPENSTREETMAP_MAP_API",
        "fallback_reason": overpass_error,
        "overpass_state": "PARTIAL",
        "overpass_reason": overpass_error,
        "reason": reason,
    }
    return result, reason


async def fetch_overpass(client: httpx.AsyncClient) -> tuple[dict[str, Any], str | None]:
    query = """
    [out:json][timeout:12];
    (
      way["piste:type"](42.72,-0.45,42.81,-0.33);
      way["aerialway"](42.72,-0.45,42.81,-0.33);
      way["piste:type"](42.66,-0.33,42.75,-0.22);
      way["aerialway"](42.66,-0.33,42.75,-0.22);
    );
    out geom;
    """
    overpass_error = None
    try:
        response = await client.post(OVERPASS_URL, data={"data": query}, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
        response.raise_for_status()
        payload = response.json()
        features = []
        for element in payload.get("elements", [])[:250]:
            geometry = element.get("geometry")
            if not isinstance(geometry, list) or len(geometry) < 2:
                continue
            coords = [[finite(point.get("lon")), finite(point.get("lat"))] for point in geometry]
            if any(lon is None or lat is None for lon, lat in coords):
                continue
            tags = element.get("tags", {})
            features.append({
                "type": "Feature",
                "id": f"osm-{element.get('type')}-{element.get('id')}",
                "geometry": {"type": "LineString", "coordinates": coords},
                "properties": {"name": tags.get("name"), "piste_type": tags.get("piste:type"), "aerialway": tags.get("aerialway"), "source": "OpenStreetMap Overpass API"},
            })
        if features:
            return {
                "status": "AVAILABLE",
                "source": "OpenStreetMap Overpass API",
                "source_url": OVERPASS_URL,
                "retrieved_at": now_utc(),
                "features": features,
                "feature_count": len(features),
                "overpass_state": "LIVE",
                "overpass_reason": None,
                "fallback_source": None,
                "reason": None,
            }, None
        overpass_error = "Overpass returned zero piste/aerialway geometries."
    except Exception as exc:
        overpass_error = f"{type(exc).__name__}: {exc}"
    return await fetch_osm_map_fallback(client, overpass_error)


def daily_summary(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        try:
            stamp = datetime.fromisoformat(str(row["valid_at"]).replace("Z", "+00:00"))
            if stamp.tzinfo is None or stamp.utcoffset() is None:
                continue
            grouped[stamp.astimezone(timezone.utc).date().isoformat()].append(row)
        except (KeyError, TypeError, ValueError):
            continue
    result = []
    for day, items in sorted(grouped.items()):
        temps = [finite(x.get("temperature_c")) for x in items]
        temps = [x for x in temps if x is not None]
        day_start = datetime.fromisoformat(day + "T00:00:00+00:00")
        day_end = day_start + timedelta(days=1)
        intervals = []
        invalid_interval = False
        for row in rows:
            try:
                interval_start = datetime.fromisoformat(str(row["valid_at"]).replace("Z", "+00:00"))
                if interval_start.tzinfo is None or interval_start.utcoffset() is None:
                    continue
                interval_start = interval_start.astimezone(timezone.utc)
            except (KeyError, TypeError, ValueError):
                continue
            if not day_start <= interval_start < day_end:
                continue
            period_hours = finite(row.get("precipitation_period_hours"))
            precipitation = finite(row.get("precipitation_mm"))
            if period_hours is None or not 0 < period_hours <= 12 or precipitation is None or precipitation < 0:
                invalid_interval = True
                continue
            interval_end = interval_start + timedelta(hours=period_hours)
            if interval_end > day_end:
                invalid_interval = True
                continue
            intervals.append((interval_start, interval_end, precipitation))
        intervals.sort(key=lambda item: item[0])
        covered_until = day_start
        precipitation_total = 0.0
        coverage_hours = 0.0
        contiguous_from_midnight = True
        previous_end = None
        for interval_start, interval_end, precipitation in intervals:
            if previous_end is not None and interval_start < previous_end:
                invalid_interval = True
                continue
            coverage_hours += (interval_end - interval_start).total_seconds() / 3600
            if interval_start != covered_until:
                contiguous_from_midnight = False
            precipitation_total += precipitation
            covered_until = interval_end
            previous_end = interval_end
        complete = covered_until == day_end and contiguous_from_midnight and not invalid_interval
        result.append({
            "date": day,
            "temperature_min_c": min(temps) if temps else None,
            "temperature_max_c": max(temps) if temps else None,
            "temperature_sample_count": len(temps),
            "temperature_coverage_status": "SAMPLED_NOT_COMPLETE_DAILY_EXTREMA" if temps else "NO_DATA",
            "precipitation_mm_sum_of_forecast_intervals": round(precipitation_total, 1) if complete else None,
            "precipitation_coverage_status": "COMPLETE" if complete else "PARTIAL",
            "precipitation_coverage_hours": round(coverage_hours, 1),
            "forecast_steps": len(items),
        })
    return result

def aggregate_forecast_status(forecasts: dict[str, dict[str, Any]]) -> tuple[str, str | None]:
    states = [str(forecasts.get(area, {}).get("freshness", "ERROR")).upper() for area in AREAS]
    if any(state == "STALE" for state in states):
        return "STALE", "At least one resort forecast is stale; modelled alerts and planning windows abstain."
    if any(state != "LIVE" for state in states):
        return "PARTIAL", "At least one resort forecast is missing or has an invalid provider state."
    return "AVAILABLE", None


def make_alerts(forecasts: dict[str, dict[str, Any]], generated_at: str) -> dict[str, Any]:
    alerts = []
    partial = []
    for area, bundle in forecasts.items():
        freshness = str(bundle.get("freshness", "LIVE")).upper()
        if freshness != "LIVE":
            partial.append(f"{area}:forecast_{freshness.lower()}")
            continue
        rows = bundle.get("rows", [])
        if not rows:
            partial.append(f"{area}:forecast_missing")
            continue
        try:
            now = datetime.fromisoformat(str(generated_at).replace("Z", "+00:00"))
            if now.tzinfo is None or now.utcoffset() is None:
                raise ValueError("generated_timestamp_without_timezone")
            now = now.astimezone(timezone.utc)
            valid_stamps = []
            for row in rows:
                stamp = datetime.fromisoformat(str(row["valid_at"]).replace("Z", "+00:00"))
                if stamp.tzinfo is not None and stamp.utcoffset() is not None:
                    stamp = stamp.astimezone(timezone.utc)
                    if stamp >= now:
                        valid_stamps.append(stamp)
            if not valid_stamps:
                raise ValueError("no_future_forecast_timestamps")
            start = min(valid_stamps)
            if (start - now).total_seconds() > 2 * 60 * 60:
                raise ValueError("first_future_forecast_timestamp_is_over_two_hours_away")
        except (KeyError, TypeError, ValueError):
            partial.append(f"{area}:forecast_start_invalid_or_not_future")
            continue
        end = start + timedelta(hours=24)
        intervals = []
        for row in rows:
            try:
                valid_at = datetime.fromisoformat(str(row["valid_at"]).replace("Z", "+00:00"))
                if valid_at.tzinfo is None or valid_at.utcoffset() is None:
                    continue
                valid_at = valid_at.astimezone(timezone.utc)
            except (KeyError, TypeError, ValueError):
                continue
            period_hours = finite(row.get("precipitation_period_hours"))
            if period_hours is None or not 0 < period_hours <= 12:
                continue
            interval_end = valid_at + timedelta(hours=period_hours)
            if start <= valid_at and interval_end <= end:
                intervals.append((valid_at, interval_end, row))
        intervals.sort(key=lambda item: item[0])

        # Precipitation is evaluated only when the full 24-hour interval chain is contiguous.
        window = []
        covered_until = start
        for interval_start, interval_end, row in intervals:
            if interval_start != covered_until:
                break
            window.append(row)
            covered_until = interval_end
            if covered_until == end:
                break
        if covered_until != end:
            partial.append(f"{area}:24h_precipitation_window_incomplete")
        else:
            precip = [finite(row.get("precipitation_mm")) for row in window]
            precip_total = sum(precip) if precip and all(value is not None and value >= 0 for value in precip) else None
            if precip_total is None:
                partial.append(f"{area}:24h_precipitation_incomplete")
            elif precip_total >= 20:
                alerts.append({
                    "id": f"{area}-PRECIP-24H", "area": area, "type": "PRECIPITATION",
                    "severity": "SCREENING", "value_mm": round(precip_total, 1),
                    "horizon": "24h", "window_hours": 24,
                    "window_start_utc": start.isoformat().replace("+00:00", "Z"),
                    "window_end_utc": end.isoformat().replace("+00:00", "Z"),
                    "threshold_mm": 20, "source": bundle.get("source"),
                    "classification": "forecast_screening_not_official_warning",
                })

        # Wind is independent of precipitation interval availability. Require 24 consecutive hourly gusts.
        wind_samples = []
        for row in rows:
            try:
                valid_at = datetime.fromisoformat(str(row["valid_at"]).replace("Z", "+00:00"))
                if valid_at.tzinfo is None or valid_at.utcoffset() is None:
                    continue
                valid_at = valid_at.astimezone(timezone.utc)
            except (KeyError, TypeError, ValueError):
                continue
            if not start <= valid_at < end:
                continue
            gust = finite(row.get("wind_gust_kmh"))
            if gust is not None and gust >= 0:
                wind_samples.append((valid_at, gust))
        wind_samples.sort(key=lambda item: item[0])
        expected_times = [start + timedelta(hours=offset) for offset in range(24)]
        if [stamp for stamp, _ in wind_samples] != expected_times:
            partial.append(f"{area}:24h_wind_window_incomplete")
        else:
            gust_max = max(value for _, value in wind_samples)
            if gust_max >= 60:
                alerts.append({
                    "id": f"{area}-WIND-24H", "area": area, "type": "WIND_GUST",
                    "severity": "SCREENING", "value_kmh": round(gust_max, 1),
                    "horizon": "24h", "window_hours": 24,
                    "window_start_utc": start.isoformat().replace("+00:00", "Z"),
                    "window_end_utc": end.isoformat().replace("+00:00", "Z"),
                    "threshold_kmh": 60, "source": bundle.get("source"),
                    "classification": "forecast_screening_not_official_warning",
                })
    return {
        "schema_version": "1.0",
        "generated_at": generated_at,
        "status": "STALE" if any("forecast_stale" in item for item in partial) else ("PARTIAL" if partial else "EVALUATED"),
        "reason": "; ".join(partial) if partial else None,
        "alerts": alerts,
        "maximum_window_hours": 24,
        "thresholds": {
            "precipitation_24h_mm": 20,
            "wind_gust_24h_kmh": 60,
            "status": "UNVALIDATED_DEFAULTS_NOT_OPERATOR_APPROVED",
        },
        "uncertainty": {
            "status": "NOT_QUANTIFIED",
            "reason": "The single-provider forecast feed does not supply calibrated probabilities of threshold exceedance.",
        },
        "classification": "screening_modelled_not_official",
        "source": "MET Norway Locationforecast 2.0",
        "source_url": METNO_URL,
        "model_updated_at_by_area": {
            area: bundle.get("model_updated_at")
            for area, bundle in forecasts.items()
        },
    }

def make_planner(forecasts: dict[str, dict[str, Any]], generated_at: str) -> dict[str, Any]:
    threshold = -2.0
    areas = {}
    partial = []
    for area in AREAS:
        bundle = forecasts.get(area, {})
        rows = bundle.get("rows", [])
        freshness = str(bundle.get("freshness", "LIVE")).upper()
        if freshness != "LIVE":
            areas[area] = {
                "favourable_forecast_hours_screening": None,
                "evaluated_hourly_intervals": 0,
                "threshold_wet_bulb_c": threshold,
                "threshold_status": "UNVALIDATED_DEFAULT",
                "status": "STALE",
                "reason": "The last valid forecast snapshot is stale; no planning window is calculated.",
                "source": bundle.get("source"),
                "observed": False,
            }
            partial.append(f"{area}:forecast_stale")
            continue
        if not rows:
            areas[area] = {
                "favourable_forecast_hours_screening": None,
                "evaluated_hourly_intervals": 0,
                "threshold_wet_bulb_c": threshold,
                "threshold_status": "UNVALIDATED_DEFAULT",
                "status": "NO_DATA",
                "reason": "No forecast rows are available for this resort.",
                "source": bundle.get("source"),
                "observed": False,
            }
            partial.append(f"{area}:forecast_missing")
            continue
        parsed_rows = []
        for row in rows:
            try:
                stamp = datetime.fromisoformat(str(row["valid_at"]).replace("Z", "+00:00"))
                if stamp.tzinfo is None or stamp.utcoffset() is None:
                    continue
                parsed_rows.append((stamp.astimezone(timezone.utc), finite(row.get("wet_bulb_c"))))
            except (KeyError, TypeError, ValueError):
                continue
        parsed_rows.sort(key=lambda item: item[0])
        try:
            current_time = datetime.fromisoformat(str(generated_at).replace("Z", "+00:00"))
            if current_time.tzinfo is None or current_time.utcoffset() is None:
                raise ValueError("generated_timestamp_without_timezone")
            current_time = current_time.astimezone(timezone.utc)
        except (TypeError, ValueError):
            current_time = datetime.now(timezone.utc)
        evaluated = 0
        favourable = 0
        for index in range(len(parsed_rows) - 1):
            start_at, start_wet_bulb = parsed_rows[index]
            end_at, end_wet_bulb = parsed_rows[index + 1]
            duration = (end_at - start_at).total_seconds()
            if start_at < current_time or duration != 3600 or start_wet_bulb is None or end_wet_bulb is None:
                continue
            evaluated += 1
            if start_wet_bulb <= threshold and end_wet_bulb <= threshold:
                favourable += 1
        if evaluated == 0:
            status = "INSUFFICIENT_HOURLY_COVERAGE"
            favourable_value = None
            reason = "No complete consecutive hourly wet-bulb intervals are available; no planning window is inferred."
            partial.append(f"{area}:hourly_coverage_insufficient")
        elif favourable:
            status = "FAVOURABLE_SCREENING_WINDOW"
            favourable_value = favourable
            reason = None
        else:
            status = "NO_FAVOURABLE_WINDOW"
            favourable_value = 0
            reason = "No complete hourly interval has wet-bulb temperature at or below -2 °C at both endpoints."
        areas[area] = {
            "favourable_forecast_hours_screening": favourable_value,
            "evaluated_hourly_intervals": evaluated,
            "threshold_wet_bulb_c": threshold,
            "threshold_status": "UNVALIDATED_DEFAULT",
            "status": status,
            "reason": reason,
            "source": bundle.get("source"),
            "observed": False,
        }
    return {
        "schema_version": "1.0",
        "generated_at": generated_at,
        "status": "PARTIAL" if partial else "AVAILABLE",
        "areas": areas,
        "thresholds": {"wet_bulb_c": threshold, "status": "UNVALIDATED_DEFAULT_NOT_OPERATOR_APPROVED"},
        "classification": "forecast_screening_only_not_machine_performance",
        "source": "MET Norway Locationforecast 2.0",
        "source_url": METNO_URL,
        "model_updated_at_by_area": {
            area: bundle.get("model_updated_at")
            for area, bundle in forecasts.items()
        },
        "reason": "; ".join(partial) if partial else None,
    }

def _snapshot_files() -> list[Path]:
    if not HISTORY_DIR.exists():
        return []
    return sorted(HISTORY_DIR.glob("*.json"), reverse=True)


def _read_previous_forecast() -> dict[str, Any] | None:
    for path in _snapshot_files():
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(payload, dict) and payload.get("forecasts"):
                return payload
        except (OSError, ValueError):
            continue
    return None


def _metno_request_cooldown_active(
    bundle: Any,
    now: datetime | None = None,
    minimum_interval_minutes: int = 360,
) -> bool:
    if not isinstance(bundle, dict):
        return False
    try:
        retrieved = datetime.fromisoformat(str(bundle["retrieved_at"]).replace("Z", "+00:00"))
        if retrieved.tzinfo is None or retrieved.utcoffset() is None:
            return False
        retrieved = retrieved.astimezone(timezone.utc)
        not_before = retrieved + timedelta(minutes=minimum_interval_minutes)
        expires_raw = bundle.get("expires_at")
        if isinstance(expires_raw, str) and expires_raw:
            try:
                expires = datetime.fromisoformat(expires_raw.replace("Z", "+00:00"))
                if expires.tzinfo is not None and expires.utcoffset() is not None:
                    not_before = max(not_before, expires.astimezone(timezone.utc))
            except ValueError:
                pass
        current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        return retrieved <= current < not_before
    except (KeyError, TypeError, ValueError):
        return False


def _cached_source_is_fresh(
    record: Any,
    max_age_minutes: int,
    now: datetime | None = None,
    partial_max_age_minutes: int = 0,
) -> bool:
    if not isinstance(record, dict):
        return False
    status = str(record.get("status", "")).upper()
    if status == "AVAILABLE":
        ttl = max_age_minutes
    elif status == "PARTIAL" and partial_max_age_minutes > 0:
        ttl = partial_max_age_minutes
    else:
        return False
    try:
        retrieved = datetime.fromisoformat(str(record["retrieved_at"]).replace("Z", "+00:00"))
        if retrieved.tzinfo is None or retrieved.utcoffset() is None:
            return False
        age = ((now or datetime.now(timezone.utc)).astimezone(timezone.utc) - retrieved.astimezone(timezone.utc)).total_seconds() / 60
        return 0 <= age < ttl
    except (KeyError, TypeError, ValueError):
        return False


def validate_contracts(products: dict[str, dict[str, Any]]) -> None:
    if tuple(products) != CONTRACTS:
        raise ValueError("contract_names_mismatch")
    for name, value in products.items():
        if not isinstance(value, dict) or value.get("schema_version") != "1.0":
            raise ValueError(f"{name}:invalid_contract_root")
        if not value.get("generated_at") or not value.get("status"):
            raise ValueError(f"{name}:missing_generated_at_or_status")
        if value.get("status") in {"PARTIAL", "BLOCKED", "UNAVAILABLE", "NO_DATA"} and not value.get("reason"):
            raise ValueError(f"{name}:incomplete_status_requires_reason")
    forecast = products["forecast"]
    area_data = forecast.get("areas", {})
    if any(not area_data.get(area, {}).get("rows") for area in AREAS):
        raise ValueError("forecast_missing_resort_rows")
    rows = sum(len(bundle.get("rows", [])) for bundle in area_data.values())
    if rows <= 0:
        raise ValueError("forecast_has_zero_rows")
    if int(forecast.get("horizon_days") or 0) < 7 or any(int(area_data[area].get("horizon_days") or 0) < 7 for area in AREAS):
        raise ValueError("forecast_horizon_less_than_7_days")
    if products["alerts"].get("maximum_window_hours") != 24:
        raise ValueError("alerts_window_must_be_24h")
    if len(products["map"].get("centres", [])) != 2:
        raise ValueError("map_requires_both_resorts")
    if not products["map"].get("features") and not products["map"].get("reason"):
        raise ValueError("map_without_features_requires_reason")


def recover_atomic_publication() -> None:
    backup = DATA_ROOT / ".previous"
    if not backup.exists():
        return
    if CURRENT_DIR.exists():
        shutil.rmtree(backup)
    else:
        backup.replace(CURRENT_DIR)


def publish_atomic(products: dict[str, dict[str, Any]]) -> None:
    validate_contracts(products)
    DATA_ROOT.mkdir(parents=True, exist_ok=True)
    recover_atomic_publication()
    stage = DATA_ROOT / f".stage-{uuid.uuid4().hex}"
    backup = DATA_ROOT / ".previous"
    stage.mkdir()
    try:
        for name, payload in products.items():
            (stage / f"{name}.json").write_text(json.dumps(payload, ensure_ascii=False, allow_nan=False, indent=2) + "\n", encoding="utf-8")
        for name in CONTRACTS:
            json.loads((stage / f"{name}.json").read_text(encoding="utf-8"))
        if backup.exists():
            shutil.rmtree(backup)
        if CURRENT_DIR.exists():
            CURRENT_DIR.replace(backup)
        try:
            stage.replace(CURRENT_DIR)
        except Exception:
            if backup.exists() and not CURRENT_DIR.exists():
                backup.replace(CURRENT_DIR)
            raise
        if backup.exists():
            shutil.rmtree(backup)
    finally:
        if stage.exists():
            shutil.rmtree(stage, ignore_errors=True)


async def refresh_all() -> dict[str, Any]:
    if not metno_terms_accepted():
        raise RuntimeError("METNO_TERMS_ACCEPTANCE_REQUIRED: an authorized human must accept MET Norway Terms of Service before refreshing or reusing provider data")
    async with _refresh_lock:
        DATA_ROOT.mkdir(parents=True, exist_ok=True)
        recover_atomic_publication()
        HISTORY_DIR.mkdir(parents=True, exist_ok=True)
        previous = _read_previous_forecast()
        previous_forecasts = previous.get("forecasts", {}) if isinstance(previous, dict) else {}
        now_dt = datetime.now(timezone.utc)
        forecasts: dict[str, dict[str, Any]] = {}
        areas_to_fetch = []
        for area in AREAS:
            cached = previous_forecasts.get(area) if isinstance(previous_forecasts, dict) else None
            if isinstance(cached, dict) and _forecast_cache_matches_request(cached, area) and _metno_request_cooldown_active(cached, now_dt):
                reused = dict(cached)
                reused["cooldown_reused"] = True
                try:
                    model_stamp = datetime.fromisoformat(str(reused["model_updated_at"]).replace("Z", "+00:00"))
                    if model_stamp.tzinfo is None or model_stamp.utcoffset() is None:
                        raise ValueError("model_timestamp_without_timezone")
                    model_age = (now_dt - model_stamp.astimezone(timezone.utc)).total_seconds() / 60
                    if model_age < 0:
                        reused["freshness"] = "ERROR"
                    elif model_age >= MAX_MODEL_AGE_MINUTES or str(reused.get("freshness", "LIVE")).upper() == "STALE":
                        reused["freshness"] = "STALE"
                    else:
                        reused["freshness"] = "LIVE"
                except (KeyError, TypeError, ValueError):
                    reused["freshness"] = "STALE"
                forecasts[area] = reused
            else:
                areas_to_fetch.append(area)
        current_contracts_exist = all((CURRENT_DIR / f"{name}.json").is_file() for name in CONTRACTS)
        freshness_changed = True
        if current_contracts_exist:
            try:
                current_forecast = read_contract("forecast")
                current_areas = current_forecast.get("areas", {}) if isinstance(current_forecast.get("areas"), dict) else {}
                freshness_changed = any(
                    str(current_areas.get(area, {}).get("freshness", "UNKNOWN")).upper()
                    != str(forecasts.get(area, {}).get("freshness", "UNKNOWN")).upper()
                    for area in AREAS
                )
            except (OSError, ValueError, KeyError, TypeError):
                freshness_changed = True
        if not areas_to_fetch and current_contracts_exist and not freshness_changed:
            return {
                "status": "SKIPPED_PROVIDER_COOLDOWN",
                "reason": "MET Norway's global forecast for locations outside the Nordic region is refreshed on a six-hour cadence; HTTP Expires is also honoured.",
                "next_refresh_interval_seconds": REFRESH_INTERVAL_SECONDS,
                "areas_reused": list(forecasts),
            }
        timeout = httpx.Timeout(12.0, connect=5.0)
        errors = {}
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            results = await asyncio.gather(
                *(fetch_metno(
                    client, area,
                    cached_bundle=(
                        previous_forecasts.get(area)
                        if isinstance(previous_forecasts, dict)
                        and isinstance(previous_forecasts.get(area), dict)
                        and _forecast_cache_matches_request(previous_forecasts[area], area)
                        else None
                    ),
                ) for area in areas_to_fetch),
                return_exceptions=True,
            )
            for area, result in zip(areas_to_fetch, results):
                if isinstance(result, Exception):
                    errors[area] = f"{type(result).__name__}: {result}"
                else:
                    result.setdefault("freshness", "LIVE")
                    result["cooldown_reused"] = False
                    forecasts[area] = result
            for area in AREAS:
                if area not in forecasts and area in previous_forecasts:
                    fallback = dict(previous_forecasts[area])
                    model_stamp = parse_aware_timestamp(fallback.get("model_updated_at"))
                    if model_stamp is None:
                        fallback["freshness"] = "ERROR"
                    else:
                        model_age = (now_dt - model_stamp).total_seconds()
                        if model_age < 0:
                            fallback["freshness"] = "ERROR"
                        elif model_age >= MAX_MODEL_AGE_SECONDS:
                            fallback["freshness"] = "STALE"
                        else:
                            fallback["freshness"] = "LIVE"
                    fallback["reason"] = errors.get(area) or "Latest provider request failed; retaining last valid snapshot."
                    fallback["latest_retrieval_error"] = errors.get(area)
                    forecasts[area] = fallback
            if not forecasts:
                raise RuntimeError("MET Norway unavailable and no previous valid snapshot exists: " + json.dumps(errors, ensure_ascii=False))
            missing = [area for area in AREAS if area not in forecasts or not forecasts[area].get("rows")]
            if missing:
                raise RuntimeError("No current or cached forecast for required resorts: " + ", ".join(missing) + "; " + json.dumps(errors, ensure_ascii=False))
            cached_elevation = previous.get("elevation") if isinstance(previous, dict) else None
            cached_map = previous.get("map") if isinstance(previous, dict) else None

            async def elevation_source():
                if _cached_source_is_fresh(cached_elevation, 10080, partial_max_age_minutes=1440):
                    return cached_elevation, None
                return await fetch_elevations(client)

            async def map_source():
                if _cached_source_is_fresh(cached_map, 1440, partial_max_age_minutes=360):
                    return cached_map, None
                return await fetch_overpass(client)

            (elevation, elevation_error), (overpass, overpass_error) = await asyncio.gather(
                elevation_source(), map_source()
            )
        generated = now_utc()
        for area, bundle in forecasts.items():
            bundle.setdefault("freshness", "LIVE")
            bundle.setdefault("reason", errors.get(area))
        forecast_status, forecast_reason = aggregate_forecast_status(forecasts)
        forecast_rows = sum(len(bundle.get("rows", [])) for bundle in forecasts.values())
        horizon = min((int(forecasts[area].get("horizon_days") or 0) for area in AREAS), default=0)
        if forecast_rows <= 0 or horizon < 7:
            raise RuntimeError(f"forecast validation failed: rows={forecast_rows}, horizon_days={horizon}")
        alerts = make_alerts(forecasts, generated)
        if alerts["status"] == "PARTIAL" and not alerts["reason"]:
            alerts["reason"] = "At least one 24-hour window is incomplete."
        snapshot = {"generated_at": generated, "forecasts": forecasts, "elevation": elevation, "map": overpass, "alerts": alerts}
        snap_path = HISTORY_DIR / (generated.replace(":", "").replace("-", "") + ".json")
        tmp_path = snap_path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(snapshot, ensure_ascii=False, allow_nan=False), encoding="utf-8")
        tmp_path.replace(snap_path)
        snapshots = _snapshot_files()
        for stale in snapshots[MAX_SNAPSHOT_COUNT:]:
            stale.unlink(missing_ok=True)
        history_items = []
        for path in _snapshot_files():
            try:
                item = json.loads(path.read_text(encoding="utf-8"))
                snapshot_alerts = item.get("alerts", {}) if isinstance(item.get("alerts"), dict) else {}
                snapshot_alert_list = snapshot_alerts.get("alerts", []) if isinstance(snapshot_alerts.get("alerts"), list) else []
                history_items.append({"snapshot": path.name, "generated_at": item.get("generated_at"), "forecast_rows": sum(len(x.get("rows", [])) for x in item.get("forecasts", {}).values()), "alert_count": len(snapshot_alert_list), "alert_status": snapshot_alerts.get("status"), "status": "PERSISTED"})
            except (OSError, ValueError):
                continue
        conditions = {
            "schema_version": "1.0", "generated_at": generated, "status": forecast_status,
            "source": "MET Norway Locationforecast 2.0", "source_url": METNO_URL,
            "data_type": "forecast_not_observation", "observed": False,
            "areas": {area: (bundle["rows"][0] if bundle.get("rows") else None) for area, bundle in forecasts.items()},
            "reason": forecast_reason or (None if all(bundle.get("rows") for bundle in forecasts.values()) else "One resort has no forecast; values remain null."),
        }
        daily = {area: daily_summary(bundle.get("rows", [])) for area, bundle in forecasts.items()}
        forecast_contract = {
            "schema_version": "1.0", "generated_at": generated, "status": forecast_status,
            "source": "MET Norway Locationforecast 2.0", "source_url": METNO_URL,
            "model_basis": "For Spain and other locations outside the Nordic region, MET Norway documents use of its global high-resolution ECMWF forecast model.",
            "provider_update_interval_hours": 6,
            "areas": forecasts, "daily": daily, "horizon_days": horizon,
            "reason": forecast_reason or (None if all(bundle.get("rows") for bundle in forecasts.values()) else "A resort forecast is unavailable; last valid snapshot retained where present."),
        }
        map_contract = {
            "schema_version": "1.0", "generated_at": generated, "status": overpass.get("status", "PARTIAL"),
            "source": overpass.get("source", "OpenStreetMap + Overpass API"), "source_url": overpass.get("source_url", OVERPASS_URL),
            "retrieved_at": overpass.get("retrieved_at"),
            "freshness_minutes": 1440,
            "elevation_retrieved_at": elevation.get("retrieved_at"),
            "attribution": "© OpenStreetMap contributors",
            "centres": [
                {
                    "name": area,
                    "latitude": coords["latitude"],
                    "longitude": coords["longitude"],
                    "elevation_m": elevation.get("elevation_m", {}).get(area),
                    "elevation_source": "OpenTopoData SRTM90m" if elevation.get("elevation_m", {}).get(area) is not None else "UNAVAILABLE",
                }
                for area, coords in AREAS.items()
            ],
            "features": overpass.get("features", []), "feature_count": overpass.get("feature_count", 0),
            "feature_counts_by_area": overpass.get("feature_counts_by_area", {}),
            "overpass_state": overpass.get("overpass_state", overpass.get("status", "PARTIAL")),
            "fallback_source": overpass.get("fallback_source"),
            "fallback_reason": overpass.get("fallback_reason"),
            "reason": overpass.get("reason"),
        }
        if map_contract["status"] == "PARTIAL" and not map_contract["reason"]:
            map_contract["reason"] = "OpenStreetMap features are incomplete."
        history_contract = {
            "schema_version": "1.0", "generated_at": generated, "status": "AVAILABLE" if len(history_items) > 1 else "PARTIAL",
            "source": "NIEVE persistent forecast snapshots", "items": history_items,
            "reason": None if len(history_items) > 1 else "Only the first valid snapshot exists; historical comparisons will populate after later refresh cycles.",
        }
        comparison_areas = {}
        for area, bundle in forecasts.items():
            first = bundle.get("rows", [{}])[0] if bundle.get("rows") else {}
            comparison_areas[area] = {"temperature_c": first.get("temperature_c"), "precipitation_mm_next_interval": first.get("precipitation_mm"), "wind_gust_kmh": first.get("wind_gust_kmh"), "horizon_days": bundle.get("horizon_days"), "freshness": bundle.get("freshness", "LIVE")}
        comparison = {
            "schema_version": "1.0",
            "generated_at": generated,
            "status": forecast_status,
            "source": "MET Norway Locationforecast 2.0",
            "source_url": METNO_URL,
            "model_updated_at_by_area": {area: bundle.get("model_updated_at") for area, bundle in forecasts.items()},
            "areas": comparison_areas,
            "reason": forecast_reason or (None if all(bundle.get("rows") for bundle in forecasts.values()) else "One resort has no current forecast."),
        }
        planner = make_planner(forecasts, generated)
        metno_timestamps = [bundle.get("model_updated_at") or bundle.get("retrieved_at") for bundle in forecasts.values() if bundle.get("model_updated_at") or bundle.get("retrieved_at")]
        metno_last_ok = min(metno_timestamps) if metno_timestamps else None
        reliability_sources = []
        for area, bundle in forecasts.items():
            freshness_state = str(bundle.get("freshness", "LIVE")).upper()
            feed_state = "STALE" if freshness_state == "STALE" else ("ERROR" if freshness_state != "LIVE" or area in errors else "LIVE")
            reliability_sources.append({
                "id": "met_norway_" + area.lower(),
                "name": "MET Norway Locationforecast 2.0 · " + area,
                "state": feed_state,
                "retrieved_at": bundle.get("retrieved_at"),
                "source_updated_at": bundle.get("model_updated_at"),
                "freshness_minutes": MAX_MODEL_AGE_MINUTES,
                "source_url": METNO_URL,
                "license": "CC BY 4.0",
                "license_status": "CC_BY_4_0; MET_NO_TERMS_ACCEPTANCE_REQUIRED",
                "license_url": "https://creativecommons.org/licenses/by/4.0/",
                "attribution": "MET Norway; meteorological fields processed by NIEVE",
                "terms_url": "https://docs.api.met.no/doc/TermsOfService",
                "terms_acceptance_required": True,
                "terms_accepted": metno_terms_accepted(),
                "reason": errors.get(area) or bundle.get("reason"),
            })
        reliability_sources.extend([
            {"id": "OPENTOPO_DATA", "name": "OpenTopoData SRTM90m", "state": elevation.get("status"), "retrieved_at": elevation.get("retrieved_at"), "freshness_minutes": 10080, "source_url": OPENTOPO_URL, "license": "SRTM v3 (USGS dataset)", "license_status": "FREE_PUBLIC_API; 1_REQUEST_PER_SECOND; 1000_REQUESTS_PER_DAY; COMMERCIAL_REUSE_NOT_EXPLICITLY_STATED", "license_url": "https://lpdaac.usgs.gov/products/srtmgl1v003/", "attribution": "OpenTopoData; SRTM v3 / USGS", "reason": elevation.get("reason")},
            {"id": "OVERPASS", "name": "Overpass API", "state": overpass.get("overpass_state", overpass.get("status")), "retrieved_at": overpass.get("retrieved_at"), "freshness_minutes": 1440, "source_url": OVERPASS_URL, "license": "ODbL 1.0", "license_status": "ODBL_1_0", "license_url": "https://opendatacommons.org/licenses/odbl/1-0/", "attribution": "© OpenStreetMap contributors", "reason": overpass.get("overpass_reason", overpass.get("reason"))},
            {"id": "OPENSTREETMAP_API", "name": "OpenStreetMap bounded map API", "state": "LIVE" if overpass.get("fallback_source") == "OPENSTREETMAP_MAP_API" else "DISABLED", "retrieved_at": overpass.get("retrieved_at"), "freshness_minutes": 1440, "source_url": OSM_MAP_URL, "license": "ODbL 1.0", "license_status": "ODBL_1_0", "license_url": "https://opendatacommons.org/licenses/odbl/1-0/", "attribution": "© OpenStreetMap contributors", "reason": overpass.get("fallback_reason") if overpass.get("fallback_source") else "Fallback was not used in this refresh."},
            {"id": "NOMINATIM", "name": "Nominatim geocoding", "state": "DISABLED", "retrieved_at": None, "freshness_minutes": 60, "source_url": NOMINATIM_URL, "license": "ODbL 1.0 (OpenStreetMap data)", "license_status": "ODBL_1_0; SERVICE_DISABLED", "license_url": "https://opendatacommons.org/licenses/odbl/1-0/", "usage_policy_url": "https://operations.osmfoundation.org/policies/nominatim/", "attribution": "© OpenStreetMap contributors", "reason": "On-demand geocoding has not been called in this refresh."},
        ])
        area_row_counts = {area: len(forecasts[area].get("rows", [])) for area in AREAS}
        area_horizons = {area: int(forecasts[area].get("horizon_days") or 0) for area in AREAS}
        required_fields = ("temperature_c", "relative_humidity_pct", "wind_speed_kmh", "wet_bulb_c", "precipitation_mm")
        area_variable_counts = {
            area: {
                field: sum(1 for row in forecasts[area].get("rows", []) if finite(row.get(field)) is not None)
                for field in required_fields
            }
            for area in AREAS
        }
        optional_variable_counts = {
            area: {"wind_gust_kmh": sum(1 for row in forecasts[area].get("rows", []) if finite(row.get("wind_gust_kmh")) is not None)}
            for area in AREAS
        }
        reliability = build_reliability_contract(
            reliability_sources,
            forecast_rows,
            metno_last_ok,
            generated,
            area_row_counts=area_row_counts,
            area_horizons=area_horizons,
            area_variable_counts=area_variable_counts,
            optional_variable_counts=optional_variable_counts,
        )
        forecast_contract["area_row_counts"] = area_row_counts
        forecast_contract["area_horizons_days"] = area_horizons
        conditions["area_row_counts"] = area_row_counts
        conditions["area_horizons_days"] = area_horizons
        forecast_contract["status"] = reliability["forecast"]["status"].upper()
        conditions["status"] = reliability["forecast"]["status"].upper()
        if reliability["forecast"]["reason"]:
            forecast_contract["reason"] = reliability["forecast"]["reason"]
            conditions["reason"] = reliability["forecast"]["reason"]
        comparison["status"] = reliability["forecast"]["status"].upper()
        if reliability["forecast"]["reason"]:
            comparison["reason"] = reliability["forecast"]["reason"]
        products = {
            "conditions": conditions,
            "forecast": forecast_contract,
            "map": map_contract,
            "history": history_contract,
            "alerts": alerts,
            "comparison": comparison,
            "planner": planner,
            "reliability": reliability,
        }
        validate_contracts(products)
        publish_atomic(products)
        return {"status": "SUCCESS", "generated_at": generated, "contracts": list(CONTRACTS), "forecast_rows": forecast_rows, "horizon_days": horizon, "source_errors": errors}


def read_contract(name: str) -> dict[str, Any]:
    if name not in CONTRACTS:
        raise KeyError(name)
    path = CURRENT_DIR / f"{name}.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise FileNotFoundError(f"{name}.json is not available") from exc
    return payload


async def refresh_loop() -> None:
    while True:
        await asyncio.sleep(REFRESH_INTERVAL_SECONDS)
        try:
            await refresh_all()
        except Exception:
            LOG.exception("scheduled_refresh_failed")


@app.get("/", include_in_schema=False)
async def index():
    return FileResponse(ROOT / "index.html")


def require_publication_ready(readiness: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(readiness, dict) or readiness.get("data_ready") is not True:
        reason = readiness.get("readiness_reason") if isinstance(readiness, dict) else None
        raise RuntimeError("FREE_MVP_NOT_READY: " + str(reason or "publication readiness could not be established"))
    return readiness


def parse_aware_timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return None
    return parsed.astimezone(timezone.utc)


def readiness_snapshot() -> dict[str, Any]:
    counts = {}
    contract_count = 0
    for name in CONTRACTS:
        path = CURRENT_DIR / f"{name}.json"
        size = path.stat().st_size if path.is_file() else 0
        contract_count += bool(size)
        counts[name] = {"bytes": size, "exists": bool(size)}

    forecast_rows = 0
    resort_rows = {area: 0 for area in AREAS}
    area_horizons = {area: 0 for area in AREAS}
    daily_days = {area: 0 for area in AREAS}
    area_variable_counts: dict[str, dict[str, int]] = {}
    optional_variable_counts: dict[str, dict[str, int]] = {}
    forecast_status = "error"
    ready_areas: list[str] = []
    blocked_areas: dict[str, list[str]] = {area: [] for area in AREAS}
    area_warnings: dict[str, list[str]] = {area: [] for area in AREAS}
    reason = "Forecast readiness has not been established."
    try:
        forecast = read_contract("forecast")
        reliability = read_contract("reliability")
        forecast_areas = forecast.get("areas", {}) if isinstance(forecast.get("areas"), dict) else {}
        resort_rows = {
            area: len(forecast_areas.get(area, {}).get("rows", []))
            if isinstance(forecast_areas.get(area), dict) else 0
            for area in AREAS
        }
        forecast_rows = sum(resort_rows.values())

        reliability_forecast = reliability.get("forecast", {}) if isinstance(reliability.get("forecast"), dict) else {}
        forecast_status = str(reliability_forecast.get("status", "error")).lower()
        area_row_counts = reliability_forecast.get("area_row_counts", {})
        resort_rows = {
            area: min(
                len(forecast_areas.get(area, {}).get("rows", [])) if isinstance(forecast_areas.get(area), dict) else 0,
                int(area_row_counts.get(area, 0) or 0) if isinstance(area_row_counts, dict) else 0,
            )
            for area in AREAS
        }
        forecast_rows = sum(resort_rows.values())

        declared_variable_counts = reliability_forecast.get("area_variable_counts", {}) if isinstance(reliability_forecast.get("area_variable_counts"), dict) else {}
        optional_variable_counts = reliability_forecast.get("optional_variable_counts", {}) if isinstance(reliability_forecast.get("optional_variable_counts"), dict) else {}
        required_variable_counts = reliability_forecast.get("required_variable_counts", {})
        area_variable_counts = {}
        for area in AREAS:
            rows = forecast_areas.get(area, {}).get("rows", []) if isinstance(forecast_areas.get(area), dict) else []
            declared = declared_variable_counts.get(area, {}) if isinstance(declared_variable_counts.get(area, {}), dict) else {}
            area_variable_counts[area] = {
                field: min(
                    sum(1 for row in rows if isinstance(row, dict) and finite(row.get(field)) is not None),
                    int(declared.get(field, 0) or 0),
                )
                for field in required_variable_counts
            } if isinstance(required_variable_counts, dict) else {}
        stored_horizons = reliability_forecast.get("area_horizons_days", {})
        area_horizons = {
            area: min(
                int(stored_horizons.get(area, 0) or 0) if isinstance(stored_horizons, dict) else 0,
                int(forecast_areas.get(area, {}).get("horizon_days", 0) or 0) if isinstance(forecast_areas.get(area), dict) else 0,
            )
            for area in AREAS
        }

        daily_areas = forecast.get("daily", {}) if isinstance(forecast.get("daily"), dict) else {}
        daily_days = {
            area: len(daily_areas.get(area, [])) if isinstance(daily_areas.get(area), list) else 0
            for area in AREAS
        }
        source_records = reliability.get("source_status", [])
        if not isinstance(source_records, list) or not source_records:
            source_records = [*(reliability.get("sources", []) or []), *(reliability.get("blocked_sources", []) or [])]
        source_status_by_id = {
            str(item.get("id", "")).lower(): str(item.get("status", "unknown")).lower()
            for item in source_records if isinstance(item, dict)
        }
        now = datetime.now(timezone.utc)
        for area in AREAS:
            bundle = forecast_areas.get(area)
            if not isinstance(bundle, dict):
                blocked_areas[area].append("forecast_missing")
            else:
                source_status = source_status_by_id.get(f"met_norway_{area.lower()}", "unknown")
                source_error = source_status == "error"
                if source_status not in {"available", "error"}:
                    blocked_areas[area].append(f"source_{source_status}")
                model_fresh = str(bundle.get("freshness", "")).upper() == "LIVE"
                if not model_fresh:
                    blocked_areas[area].append(f"model_{str(bundle.get('freshness') or 'unknown').lower()}")
                model_updated = parse_aware_timestamp(bundle.get("model_updated_at"))
                if model_updated is None:
                    model_fresh = False
                    blocked_areas[area].append("model_timestamp_missing_or_invalid")
                else:
                    model_age = (now - model_updated).total_seconds()
                    if model_age < 0:
                        model_fresh = False
                        blocked_areas[area].append("model_timestamp_in_future")
                    elif model_age >= MAX_MODEL_AGE_SECONDS:
                        model_fresh = False
                        blocked_areas[area].append("model_stale")
                if source_error:
                    if model_fresh:
                        area_warnings[area].append("latest_retrieval_failed_using_fresh_cached_model")
                    else:
                        blocked_areas[area].append("source_error_without_fresh_last_good_model")
            if resort_rows[area] < 24:
                blocked_areas[area].append("fewer_than_24_forecast_rows")
            bundle_rows = forecast_areas.get(area, {}).get("rows", []) if isinstance(forecast_areas.get(area), dict) else []
            valid_times = [parse_aware_timestamp(row.get("valid_at")) for row in bundle_rows if isinstance(row, dict)]
            valid_times = [stamp for stamp in valid_times if stamp is not None]
            actual_horizon_days = int((max(valid_times) - now).total_seconds() // 86400) if valid_times else 0
            area_horizons[area] = min(area_horizons[area], actual_horizon_days)
            if area_horizons[area] < 7:
                blocked_areas[area].append("fewer_than_7_forecast_days")
            if daily_days[area] < 7:
                blocked_areas[area].append("fewer_than_7_daily_aggregates")
            counts_for_area = area_variable_counts.get(area, {}) if isinstance(area_variable_counts, dict) else {}
            if not isinstance(required_variable_counts, dict) or not required_variable_counts or not isinstance(counts_for_area, dict):
                blocked_areas[area].append("required_variable_coverage_missing")
            else:
                for field, minimum in required_variable_counts.items():
                    if int(counts_for_area.get(field, 0) or 0) < int(minimum):
                        blocked_areas[area].append(f"insufficient_{field}_coverage")
            if not blocked_areas[area]:
                ready_areas.append(area)

        if contract_count != len(CONTRACTS):
            reason = "Publication requires all eight contracts."
        elif len(ready_areas) == len(AREAS):
            warning_areas = [area for area in AREAS if area_warnings[area]]
            reason = (
                "All resorts pass readiness using fresh last-good models; latest provider retrieval errors remain visible for: "
                + ", ".join(warning_areas) + "."
            ) if warning_areas else None
        elif ready_areas:
            unavailable = ", ".join(area for area in AREAS if area not in ready_areas)
            reason = "Partial publication: " + ", ".join(ready_areas) + " is ready; " + unavailable + " is suppressed with explicit freshness and coverage status."
        else:
            reason = "No resort passes the independent forecast readiness gate."
        ready = contract_count == len(CONTRACTS) and bool(ready_areas)
    except Exception as exc:
        ready = False
        reason = f"Readiness could not be established: {type(exc).__name__}."

    publication_status = "AVAILABLE" if len(ready_areas) == len(AREAS) else "PARTIAL" if ready_areas else "ERROR"
    return {
        "data_ready": ready,
        "publication_status": publication_status,
        "readiness_reason": reason,
        "contract_count": contract_count,
        "contracts": counts,
        "forecast_status": forecast_status,
        "forecast_rows": forecast_rows,
        "resort_rows": resort_rows,
        "ready_areas": ready_areas,
        "blocked_areas": blocked_areas,
        "area_warnings": area_warnings,
        "area_horizons_days": area_horizons,
        "area_variable_counts": area_variable_counts,
        "optional_variable_counts": optional_variable_counts,
        "daily_days_by_area": daily_days,
        "horizon_days": min(area_horizons.values(), default=0),
    }


@app.get("/health")
async def health():
    snapshot = readiness_snapshot()
    payload = {"status": "ok", **snapshot, "generated_at": now_utc()}
    return JSONResponse(payload, status_code=200, headers={"Cache-Control": "no-store"})


@app.get("/ready")
async def ready():
    snapshot = readiness_snapshot()
    payload = {"status": snapshot.get("publication_status", "ERROR").lower() if snapshot["data_ready"] else "not_ready", **snapshot}
    return JSONResponse(
        payload,
        status_code=200 if snapshot["data_ready"] else 503,
        headers={"Cache-Control": "no-store"},
    )


@app.get("/debug/contracts")
async def debug_contracts():
    result = {}
    for name in CONTRACTS:
        path = CURRENT_DIR / f"{name}.json"
        error = None
        try:
            if not path.is_file():
                raise FileNotFoundError(name + ".json missing")
            json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
        result[name] = {"exists": path.is_file(), "bytes": path.stat().st_size if path.is_file() else 0, "error": error}
    return {"contracts": result, "count": sum(1 for value in result.values() if value["exists"] and not value["error"]), "total": 8}


@app.get("/api/contracts")
async def all_contracts():
    try:
        payload = {name: read_contract(name) for name in CONTRACTS}
        return JSONResponse(payload, headers={"Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store"})
    except FileNotFoundError as exc:
        raise HTTPException(503, str(exc))


@app.get("/data/{name}.json")
async def data(name: str):
    try:
        return JSONResponse(read_contract(name), headers={"Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store"})
    except KeyError:
        raise HTTPException(404, "unknown_contract")
    except FileNotFoundError as exc:
        raise HTTPException(503, str(exc))


@app.get("/api/geocode")
async def geocode(q: str = Query(min_length=2, max_length=120)):
    global _last_geocode_at
    async with _geocode_lock:
        wait = 1.0 - (time.monotonic() - _last_geocode_at)
        if wait > 0:
            await asyncio.sleep(wait)
        _last_geocode_at = time.monotonic()
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(8.0, connect=4.0), follow_redirects=True) as client:
            response = await client.get(NOMINATIM_URL, params={"q": q, "format": "jsonv2", "limit": 5}, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
            response.raise_for_status()
            payload = response.json()
        return {"status": "AVAILABLE", "source": "Nominatim", "source_url": NOMINATIM_URL, "results": payload if isinstance(payload, list) else []}
    except Exception as exc:
        return {"status": "UNAVAILABLE", "source": "Nominatim", "source_url": NOMINATIM_URL, "results": [], "reason": str(exc)}


@app.post("/api/refresh")
async def manual_refresh(x_nieve_refresh_token: str | None = Header(default=None)):
    if not REFRESH_TOKEN:
        raise HTTPException(404, "manual_refresh_disabled")
    if not x_nieve_refresh_token or not secrets.compare_digest(x_nieve_refresh_token, REFRESH_TOKEN):
        raise HTTPException(403, "refresh_forbidden")
    try:
        return await refresh_all()
    except Exception as exc:
        raise HTTPException(503, detail={"status": "FAILED", "reason": str(exc)})



