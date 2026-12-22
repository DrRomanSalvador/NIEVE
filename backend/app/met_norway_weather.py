"""MET Norway Locationforecast adapter for independent resort weather context.

This provider is not fed into the experimental snowpack engine. Its irregular
1 h / 6 h forecast intervals are preserved exactly; precipitation remains an
interval total and is never redistributed into synthetic hourly values.
"""
import asyncio
import copy
import json
import logging
import math
import os
import re
import time
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import httpx

SOURCE_ID = "MET_NORWAY_LOCATIONFORECAST_2_0"
SOURCE_URL = "https://api.met.no/weatherapi/locationforecast/2.0/complete"
ATTRIBUTION = "Data from MET Norway (CC BY 4.0)"
MIN_CACHE_SECONDS = 3 * 60 * 60
MAX_STALE_SECONDS = 18 * 60 * 60
MAX_SOURCE_AGE_SECONDS = 12 * 60 * 60
MAX_RESPONSE_BYTES = 5 * 1024 * 1024
logger = logging.getLogger(__name__)
REQUEST_TIMEOUT = httpx.Timeout(12.0, connect=5.0)
RESORTS = {
    "formigal": (42.7625, -0.3928),
    "panticosa": (42.7044, -0.2753),
}
_cache: dict[tuple[float, float], dict] = {}
_locks: dict[tuple[float, float], asyncio.Lock] = {}
_locks_guard = asyncio.Lock()


def _utc_datetime(value: str | None, field: str) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"met_norway_{field}_invalid") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"met_norway_{field}_must_be_timezone_aware")
    return parsed.astimezone(timezone.utc)


def _header_datetime(value: str | None, field: str) -> datetime | None:
    if not value:
        return None
    try:
        parsed = parsedate_to_datetime(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"met_norway_{field}_header_invalid") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _number(value, field: str, *, minimum: float, maximum: float) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool):
        raise ValueError(f"met_norway_{field}_boolean_invalid")
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"met_norway_{field}_not_numeric") from exc
    if not math.isfinite(result) or not minimum <= result <= maximum:
        raise ValueError(f"met_norway_{field}_outside_supported_range")
    return result


def parse_locationforecast(payload: dict, *, retrieved_at: datetime | None = None, requested_lat: float | None = None, requested_lon: float | None = None) -> dict:
    if not isinstance(payload, dict):
        raise ValueError("met_norway_payload_not_object")
    properties = payload.get("properties")
    timeseries = properties.get("timeseries") if isinstance(properties, dict) else None
    if not isinstance(timeseries, list) or len(timeseries) < 2:
        raise ValueError("met_norway_timeseries_missing_or_too_short")

    provider_grid_point = None
    geometry = payload.get("geometry")
    coordinates = geometry.get("coordinates") if isinstance(geometry, dict) else None
    if coordinates is not None:
        if not isinstance(coordinates, list) or len(coordinates) < 2:
            raise ValueError("met_norway_grid_point_invalid")
        grid_lon = _number(coordinates[0], "grid_longitude", minimum=-180, maximum=180)
        grid_lat = _number(coordinates[1], "grid_latitude", minimum=-90, maximum=90)
        grid_altitude = _number(coordinates[2], "grid_altitude_m", minimum=-500, maximum=9000) if len(coordinates) > 2 else None
        if requested_lat is not None and requested_lon is not None:
            if abs(grid_lat - float(requested_lat)) > 0.15 or abs(grid_lon - float(requested_lon)) > 0.20:
                raise ValueError("met_norway_grid_point_mismatch")
        provider_grid_point = {
            "latitude": grid_lat,
            "longitude": grid_lon,
            "altitude_m": grid_altitude,
        }

    rows = []
    previous_time = None
    resolutions = set()
    for index, item in enumerate(timeseries):
        if not isinstance(item, dict):
            raise ValueError(f"met_norway_timeseries_item_{index}_invalid")
        timestamp = _utc_datetime(item.get("time"), f"timestamp_{index}")
        if timestamp is None:
            raise ValueError(f"met_norway_timeseries_item_{index}_timestamp_missing")
        if previous_time is not None:
            delta = (timestamp - previous_time).total_seconds() / 3600
            if delta <= 0 or delta > 12 or not math.isclose(delta, round(delta), abs_tol=1e-8):
                raise ValueError("met_norway_timeseries_not_strictly_increasing_or_gap_over_12h")
            resolutions.add(int(round(delta)))
        previous_time = timestamp

        data = item.get("data")
        instant = data.get("instant") if isinstance(data, dict) else None
        details = instant.get("details") if isinstance(instant, dict) else None
        if not isinstance(details, dict):
            raise ValueError(f"met_norway_instant_details_missing_{index}")

        temperature = _number(details.get("air_temperature"), "temperature_c", minimum=-90, maximum=60)
        wind_ms = _number(details.get("wind_speed"), "wind_speed_ms", minimum=0, maximum=120)
        gust_ms = _number(details.get("wind_speed_of_gust"), "wind_gust_ms", minimum=0, maximum=150)
        direction = _number(details.get("wind_from_direction"), "wind_direction_deg", minimum=0, maximum=360)
        humidity = _number(details.get("relative_humidity"), "relative_humidity_pct", minimum=0, maximum=100)
        cloud = _number(details.get("cloud_area_fraction"), "cloud_cover_pct", minimum=0, maximum=100)
        pressure = _number(details.get("air_pressure_at_sea_level"), "pressure_hpa", minimum=800, maximum=1100)
        dew_point = _number(details.get("dew_point_temperature"), "dew_point_c", minimum=-100, maximum=60)

        period_name = None
        period_hours = None
        period = None
        for key, hours in (("next_1_hours", 1), ("next_6_hours", 6), ("next_12_hours", 12)):
            candidate = data.get(key) if isinstance(data, dict) else None
            if isinstance(candidate, dict):
                period_name, period_hours, period = key, hours, candidate
                break
        period_details = period.get("details", {}) if isinstance(period, dict) else {}
        precipitation = _number(
            period_details.get("precipitation_amount") if isinstance(period_details, dict) else None,
            "precipitation_mm", minimum=0, maximum=1000,
        )
        precipitation_probability = _number(
            period_details.get("probability_of_precipitation") if isinstance(period_details, dict) else None,
            "precipitation_probability_pct", minimum=0, maximum=100,
        )
        summary = period.get("summary", {}) if isinstance(period, dict) else {}
        symbol = summary.get("symbol_code") if isinstance(summary, dict) else None
        if symbol is not None and (not isinstance(symbol, str) or len(symbol) > 80):
            raise ValueError("met_norway_symbol_code_invalid")

        rows.append({
            "time": timestamp.isoformat(),
            "temperature_c": temperature,
            "wind_kmh": None if wind_ms is None else round(wind_ms * 3.6, 3),
            "wind_gust_kmh": None if gust_ms is None else round(gust_ms * 3.6, 3),
            "wind_direction_deg": direction,
            "relative_humidity_pct": humidity,
            "cloud_cover_pct": cloud,
            "pressure_hpa": pressure,
            "dew_point_c": dew_point,
            "precipitation_mm": precipitation,
            "precipitation_period_hours": period_hours,
            "precipitation_period": period_name,
            "precipitation_probability_pct": precipitation_probability,
            "symbol_code": symbol,
        })

    if not any(row["temperature_c"] is not None for row in rows):
        raise ValueError("met_norway_temperature_unavailable")
    if not any(row["wind_kmh"] is not None for row in rows):
        raise ValueError("met_norway_wind_unavailable")

    retrieved = (retrieved_at or datetime.now(timezone.utc)).astimezone(timezone.utc)
    horizon_hours = int((datetime.fromisoformat(rows[-1]["time"]) - datetime.fromisoformat(rows[0]["time"])).total_seconds() / 3600)
    return {
        "rows": rows,
        "metadata": {
            "source_id": SOURCE_ID,
            "source_url": SOURCE_URL,
            "attribution": ATTRIBUTION,
            "license": "CC BY 4.0 / NLOD 2.0",
            "commercial_use_permitted": True,
            "source_model": "ECMWF global forecast distributed by MET Norway",
            "source_grid_resolution_km_approx": 9,
            "provider_grid_point": provider_grid_point,
            "grid_point_status": "available" if provider_grid_point is not None else "unavailable",
            "requested_coordinates": {"latitude": requested_lat, "longitude": requested_lon},
            "requested_altitude_m": None,
            "altitude_adjustment": "MET Norway global topography default; no unverified resort altitude supplied",
            "retrieved_at": retrieved.isoformat(),
            "row_count": len(rows),
            "horizon_hours": horizon_hours,
            "time_step_hours_observed": sorted(resolutions),
            "irregular_intervals_preserved": True,
            "cache_scope": "process_local_single_worker",
            "precipitation_semantics": "amount is the total for the stated 1h/6h/12h period; it is not redistributed",
            "snowfall_amount_available": False,
            "piste_level_resolution": False,
            "model_engine_input": False,
            "limitations": [
                "Global forecast grid is approximately 9 km and may not resolve complex mountain topography.",
                "Outside the Nordic region the forecast is updated approximately every six hours.",
                "Forecast intervals become irregular; original intervals are preserved without interpolation.",
                "Precipitation is an interval total, not a snowfall depth or station observation.",
                "This independent forecast is context only and is not consumed by the experimental snowpack engine.",
            ],
        },
    }


def _age_seconds(timestamp: datetime | None, now: datetime) -> int | None:
    return None if timestamp is None else int((now - timestamp).total_seconds())


def _status_for(source_updated_at: datetime | None, now: datetime, horizon_hours: int, row_count: int, grid_point_status: str) -> str:
    age = _age_seconds(source_updated_at, now)
    if horizon_hours < 24 or row_count < 12 or grid_point_status != "available":
        return "DEGRADED"
    if age is None or age < -300 or age > MAX_SOURCE_AGE_SECONDS:
        return "DEGRADED"
    return "AVAILABLE"


def _public_payload(cached: dict, *, served_from_cache: bool, stale: bool = False, fallback_reason: str | None = None) -> dict:
    result = copy.deepcopy(cached["payload"])
    metadata = result["metadata"]
    now = datetime.now(timezone.utc)
    source_updated = _utc_datetime(cached.get("source_updated_at"), "last_modified")
    source_age = _age_seconds(source_updated, now)
    source_stale = source_age is None or source_age < -300 or source_age > MAX_SOURCE_AGE_SECONDS
    stale = stale or source_stale
    status = "DEGRADED" if stale else cached["status"]
    metadata.update({
        "status": status,
        "served_from_cache": served_from_cache,
        "stale": stale,
        "source_updated_at": cached["source_updated_at"],
        "source_age_seconds": source_age,
        "retrieved_at": cached.get("retrieved_at"),
        "last_checked_at": cached.get("retrieved_at"),
        "cache_expires_at": cached["cache_expires_at"],
        "fallback_reason": fallback_reason,
    })
    result["status"] = status
    return result


async def fetch_met_norway_forecast(resort: str) -> dict:
    if resort not in RESORTS:
        raise ValueError("resort_must_be_formigal_or_panticosa")
    lat, lon = RESORTS[resort]
    key = (round(lat, 4), round(lon, 4))
    now = datetime.now(timezone.utc)
    cached = _cache.get(key)
    if cached and time.monotonic() < cached["expires_monotonic"]:
        return _public_payload(cached, served_from_cache=True)

    async with _locks_guard:
        lock = _locks.setdefault(key, asyncio.Lock())
    async with lock:
        now = datetime.now(timezone.utc)
        cached = _cache.get(key)
        if cached and time.monotonic() < cached["expires_monotonic"]:
            return _public_payload(cached, served_from_cache=True)

        user_agent = os.getenv(
            "MET_NORWAY_USER_AGENT",
            "NIEVE/0.1 https://github.com/aramonnieve/NIEVE",
        ).strip()
        has_email_contact = bool(re.search(r"[^\s@]+@[^\s@]+\.[^\s@]+", user_agent))
        has_issue_tracker = bool(re.search(r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/?", user_agent))
        if not user_agent or not (has_email_contact or has_issue_tracker):
            return {
                "status": "UNAVAILABLE", "resort": resort, "rows": [],
                "metadata": {"source_id": SOURCE_ID, "error_code": "MET_NORWAY_USER_AGENT_CONTACT_REQUIRED"},
            }

        headers = {"User-Agent": user_agent, "Accept": "application/json"}
        if cached and cached.get("last_modified"):
            headers["If-Modified-Since"] = cached["last_modified"]
        params = {"lat": f"{lat:.4f}", "lon": f"{lon:.4f}"}

        try:
            async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT, follow_redirects=True, headers=headers) as client:
                response = await client.get(SOURCE_URL, params=params)
                if response.status_code == 304 and cached:
                    expires_header = _header_datetime(response.headers.get("Expires"), "expires")
                    ttl = MIN_CACHE_SECONDS
                    if expires_header is not None:
                        ttl = max(ttl, int((expires_header - now).total_seconds()))
                    cached["expires_monotonic"] = time.monotonic() + ttl
                    cached["cache_expires_at"] = (now + timedelta(seconds=ttl)).isoformat()
                    cached["retrieved_at"] = now.isoformat()
                    cached["status"] = _status_for(
                        _utc_datetime(cached.get("source_updated_at"), "last_modified"),
                        now,
                        int(cached["payload"]["metadata"].get("horizon_hours") or 0),
                        int(cached["payload"]["metadata"].get("row_count") or 0),
                        str(cached["payload"]["metadata"].get("grid_point_status") or "unavailable"),
                    )
                    return _public_payload(cached, served_from_cache=True)
                response.raise_for_status()
                if len(response.content) > MAX_RESPONSE_BYTES:
                    raise ValueError("met_norway_response_oversized")
                source_updated_at = _header_datetime(response.headers.get("Last-Modified"), "last_modified")
                expires_header = _header_datetime(response.headers.get("Expires"), "expires")
                if source_updated_at is not None and source_updated_at > now + timedelta(minutes=5):
                    raise ValueError("met_norway_source_timestamp_in_future")
                payload = json.loads(response.content.decode("utf-8"))
                parsed = parse_locationforecast(payload, retrieved_at=now, requested_lat=lat, requested_lon=lon)
                horizon = parsed["metadata"]["horizon_hours"]
                status = _status_for(source_updated_at, now, horizon, len(parsed["rows"]), parsed["metadata"].get("grid_point_status", "unavailable"))
                ttl = MIN_CACHE_SECONDS
                if expires_header is not None:
                    ttl = max(ttl, int((expires_header - now).total_seconds()))
                cached_item = {
                    "payload": {"status": status, "resort": resort, **parsed},
                    "status": status,
                    "source_updated_at": None if source_updated_at is None else source_updated_at.isoformat(),
                    "source_age_seconds": _age_seconds(source_updated_at, now),
                    "last_modified": response.headers.get("Last-Modified"),
                    "cache_expires_at": (now + timedelta(seconds=ttl)).isoformat(),
                    "retrieved_at": now.isoformat(),
                    "fetched_monotonic": time.monotonic(),
                    "expires_monotonic": time.monotonic() + ttl,
                }
                _cache[key] = cached_item
                return _public_payload(cached_item, served_from_cache=False)
        except Exception as exc:
            logger.warning("met_norway_forecast_unavailable resort=%s error=%s", resort, type(exc).__name__)
            cached = _cache.get(key)
            if cached:
                age = max(0, int(time.monotonic() - cached.get("fetched_monotonic", time.monotonic())))
                if age <= MAX_STALE_SECONDS:
                    return _public_payload(cached, served_from_cache=True, stale=True, fallback_reason=type(exc).__name__)
            metadata = {
                "source_id": SOURCE_ID, "source_url": SOURCE_URL,
                "attribution": ATTRIBUTION, "error_code": type(exc).__name__,
                "commercial_use_permitted": True, "stale": False,
            }
            if isinstance(exc, httpx.HTTPStatusError) and exc.response is not None:
                metadata["http_status"] = exc.response.status_code
            return {
                "status": "UNAVAILABLE", "resort": resort, "rows": [],
                "metadata": metadata,
            }
