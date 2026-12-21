"""Resilient forecast adapters with TTL cache and per-key request coalescing."""
import asyncio
import hashlib
import json
import math
import os
import time
import uuid
from datetime import datetime, timezone, timedelta

import httpx

_CACHE_TTL_SECONDS = 300
_STALE_MAX_SECONDS = 6 * 60 * 60
_REQUEST_TIMEOUT_SECONDS = 8.0
_cache = {}
_locks = {}
_locks_guard = asyncio.Lock()


def _synthetic(lat, lon, *, reason=None):
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    rows = []
    for hour in range(336):
        phase = (hour % 96) / 96 * 2 * math.pi
        temperature = -3 + 4 * math.sin(phase - math.pi / 2) - 0.025 * hour / 24
        precipitation = (1 + 1.5 * math.sin(hour / 11)) if hour % 73 < 9 else 0
        temperature += 2.5 if precipitation else 0
        rows.append({
            "time": (now + timedelta(hours=hour)).isoformat(),
            "temperature_c": temperature,
            "precip_mm": precipitation,
            "rain_mm": precipitation if temperature > 1 else 0,
            "snowfall_cm": precipitation * 1.1 if temperature <= 1 else 0,
            "wind_kmh": 18 + 12 * abs(math.sin(hour / 17)),
            "radiation_wm2": max(0, 180 * math.sin(phase)),
        })
    return {
        "data": rows,
        "metadata": {
            "source": "synthetic_demo",
            "data_type": "synthetic_estimate",
            "fetched_at": now.isoformat(),
            "is_live": False,
            "stale": False,
            "synthetic": True,
            "served_from_cache": False,
            "fallback_reason": reason,
            "hourly_freezing_level_height_m": None,
            "freezing_level_status": "unavailable_synthetic",
        },
        "raw_payload_bytes": None,
    }


def _validate_open_meteo(raw):
    required = ("time", "temperature_2m", "precipitation", "rain", "snowfall",
                "wind_speed_10m", "shortwave_radiation")
    if not isinstance(raw, dict):
        raise ValueError("Open-Meteo hourly payload must be an object")
    if any(key not in raw for key in required):
        raise ValueError("Open-Meteo response is missing required hourly fields")
    if any(not isinstance(raw[key], list) for key in required):
        raise ValueError("Open-Meteo hourly fields must be arrays")
    count = min(len(raw["time"]), 336)
    if count < 336 or any(len(raw[key]) < count for key in required[1:]):
        raise ValueError("Open-Meteo response has fewer than 336 complete hourly steps")
    rows = []
    previous_timestamp = None
    for i in range(count):
        values = [raw[key][i] for key in required[1:]]
        if any(
            value is None or isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(float(value))
            for value in values
        ):
            raise ValueError("Open-Meteo response contains a missing, non-numeric or non-finite value")
        temperature, precipitation, rain, snowfall, wind, radiation = map(float, values)
        if not -90.0 <= temperature <= 60.0:
            raise ValueError("Open-Meteo temperature is outside the supported physical range")
        if any(value < 0.0 for value in (precipitation, rain, snowfall, wind, radiation)):
            raise ValueError("Open-Meteo precipitation, snowfall, wind and radiation must be non-negative")
        if precipitation > 1000.0 or rain > 1000.0 or snowfall > 1000.0:
            raise ValueError("Open-Meteo precipitation or snowfall exceeds the supported physical range")
        if wind > 250.0 or radiation > 2000.0:
            raise ValueError("Open-Meteo wind or radiation exceeds the supported physical range")
        if rain > precipitation + 1e-6:
            raise ValueError("Open-Meteo rain cannot exceed total precipitation")
        raw_time = raw["time"][i]
        try:
            timestamp = datetime.fromisoformat(str(raw_time).replace("Z", "+00:00"))
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Open-Meteo hourly timestamp at index {i} is invalid") from exc
        # The request explicitly asks Open-Meteo for timezone=UTC. Its hourly
        # timestamps may therefore be naive ISO strings representing UTC.
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)
        else:
            timestamp = timestamp.astimezone(timezone.utc)
        if timestamp.minute or timestamp.second or timestamp.microsecond:
            raise ValueError(f"Open-Meteo timestamp at index {i} is not aligned to an hourly boundary")
        if previous_timestamp is not None and timestamp - previous_timestamp != timedelta(hours=1):
            raise ValueError("Open-Meteo timestamps must be unique, ordered and exactly one hour apart")
        previous_timestamp = timestamp
        rows.append({
            "time": timestamp.isoformat(),
            "temperature_c": temperature,
            "precip_mm": precipitation,
            "rain_mm": rain,
            "snowfall_cm": snowfall,
            "wind_kmh": wind,
            "radiation_wm2": radiation,
        })
    return rows


def _extract_freezing_level_heights(raw, count):
    """Read the optional hourly 0 C level without adding it to canonical snapshot rows."""
    values = raw.get("freezing_level_height")
    if not isinstance(values, list) or len(values) < count:
        return None
    result = []
    for value in values[:count]:
        if value is None:
            result.append(None)
            continue
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            result.append(None)
            continue
        result.append(number if math.isfinite(number) else None)
    return result


async def _forecast_bundle_raw(lat, lon, mode="demo"):
    """Return forecast rows plus explicit provider/freshness provenance."""
    if mode not in ("demo", "open_meteo", "public"):
        raise ValueError("mode must be demo, open_meteo or public")
    commercial_mode = os.getenv("PILOT_COMMERCIAL_MODE", "false").strip().lower() in {"1", "true", "yes", "on"}
    if commercial_mode and mode in {"open_meteo", "public"}:
        raise RuntimeError("open_meteo_free_and_customer_api_excluded_from_commercial_mode")
    if commercial_mode and mode == "demo":
        raise RuntimeError("synthetic_weather_excluded_from_commercial_mode")
    if mode == "demo":
        return _synthetic(lat, lon, reason="demo_mode_requested")

    if mode == "public":
        api_key = ""
        url = os.getenv("PUBLIC_OPEN_METEO_URL", "https://api.open-meteo.com/v1/forecast").strip() or "https://api.open-meteo.com/v1/forecast"
        source_name = "open_meteo_public"
    else:
        api_key = os.getenv("OPEN_METEO_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError("commercial_api_key_not_configured; synthetic fallback disabled")
        url = os.getenv("OPEN_METEO_BASE_URL", "https://customer-api.open-meteo.com/v1/forecast").strip()
        if not url.startswith("https://customer-api.open-meteo.com/"):
            raise RuntimeError("commercial_endpoint_required; synthetic fallback disabled")
        source_name = "open_meteo"

    key = (round(float(lat), 4), round(float(lon), 4), source_name, hashlib.sha256((api_key or "public").encode("utf-8")).hexdigest()[:12])
    cached = _cache.get(key)
    now_mono = time.monotonic()
    if cached and now_mono < cached["expires"]:
        return {
            "data": cached["data"],
            "raw_payload_bytes": cached.get("raw_payload_bytes"),
            "metadata": {
                "source": source_name, "data_type": "forecast",
                "fetched_at": cached["fetched_at"], "is_live": True,
                "stale": False, "synthetic": False, "served_from_cache": True,
                "hourly_freezing_level_height_m": cached.get("hourly_freezing_level_height_m"),
                "freezing_level_status": "available" if any(value is not None for value in (cached.get("hourly_freezing_level_height_m") or [])) else "unavailable",
                "weather_cell_altitude_m": cached.get("weather_cell_altitude_m"),
                "weather_cell_altitude_status": "available" if cached.get("weather_cell_altitude_m") is not None else "unavailable",
            },
        }

    async with _locks_guard:
        lock = _locks.setdefault(key, asyncio.Lock())
    async with lock:
        cached = _cache.get(key)
        now_mono = time.monotonic()
        if cached and now_mono < cached["expires"]:
            return {
                "data": cached["data"],
                "raw_payload_bytes": cached.get("raw_payload_bytes"),
                "metadata": {
                    "source": source_name, "data_type": "forecast",
                    "fetched_at": cached["fetched_at"], "is_live": True,
                    "stale": False, "synthetic": False, "served_from_cache": True,
                    "hourly_freezing_level_height_m": cached.get("hourly_freezing_level_height_m"),
                    "freezing_level_status": "available" if any(value is not None for value in (cached.get("hourly_freezing_level_height_m") or [])) else "unavailable",
                    "weather_cell_altitude_m": cached.get("weather_cell_altitude_m"),
                    "weather_cell_altitude_status": "available" if cached.get("weather_cell_altitude_m") is not None else "unavailable",
                },
            }
        try:
            params = {
                "latitude": lat, "longitude": lon,
                "hourly": "temperature_2m,precipitation,rain,snowfall,wind_speed_10m,shortwave_radiation,freezing_level_height",
                "forecast_days": 14, "timezone": "UTC",
            }
            if api_key:
                params["apikey"] = api_key
            async with asyncio.timeout(_REQUEST_TIMEOUT_SECONDS):
                async with httpx.AsyncClient(timeout=7.0) as client:
                    response = await client.get(url, params=params)
                    response.raise_for_status()
                    raw_payload_bytes = bytes(response.content)
                    provider_payload = json.loads(raw_payload_bytes.decode("utf-8"))
                    raw = provider_payload["hourly"]
                    raw_cell_altitude = provider_payload.get("elevation")
                    try:
                        weather_cell_altitude = float(raw_cell_altitude)
                        if not math.isfinite(weather_cell_altitude):
                            weather_cell_altitude = None
                    except (TypeError, ValueError, OverflowError):
                        weather_cell_altitude = None
            rows = _validate_open_meteo(raw)
            freezing_levels = _extract_freezing_level_heights(raw, len(rows))
            fetched_at = datetime.now(timezone.utc).isoformat()
            _cache[key] = {
                "data": rows, "fetched_at": fetched_at,
                "hourly_freezing_level_height_m": freezing_levels,
                "weather_cell_altitude_m": weather_cell_altitude,
                "raw_payload_bytes": raw_payload_bytes,
                "expires": time.monotonic() + _CACHE_TTL_SECONDS,
            }
            return {
                "data": rows,
                "raw_payload_bytes": raw_payload_bytes,
                "metadata": {
                    "source": source_name, "data_type": "forecast",
                    "fetched_at": fetched_at, "is_live": True,
                    "stale": False, "synthetic": False,
                    "served_from_cache": False,
                    "hourly_freezing_level_height_m": freezing_levels,
                    "freezing_level_status": "available" if freezing_levels and any(value is not None for value in freezing_levels) else "unavailable",
                    "weather_cell_altitude_m": weather_cell_altitude,
                    "weather_cell_altitude_status": "available" if weather_cell_altitude is not None else "unavailable",
                },
            }
        except Exception as exc:
            cached = _cache.get(key)
            age = None if not cached else max(0.0, time.monotonic() - (cached["expires"] - _CACHE_TTL_SECONDS))
            if cached and age is not None and age <= _STALE_MAX_SECONDS:
                return {
                    "data": cached["data"],
                    "raw_payload_bytes": cached.get("raw_payload_bytes"),
                    "metadata": {
                        "source": source_name, "data_type": "forecast",
                        "fetched_at": cached["fetched_at"], "is_live": False,
                        "stale": True, "synthetic": False,
                        "served_from_cache": True, "cache_age_seconds": round(age),
                        "fallback_reason": type(exc).__name__,
                        "hourly_freezing_level_height_m": cached.get("hourly_freezing_level_height_m"),
                        "freezing_level_status": "available" if any(value is not None for value in (cached.get("hourly_freezing_level_height_m") or [])) else "unavailable",
                        "weather_cell_altitude_m": cached.get("weather_cell_altitude_m"),
                        "weather_cell_altitude_status": "available" if cached.get("weather_cell_altitude_m") is not None else "unavailable",
                    },
                }
            raise RuntimeError(f"commercial_weather_unavailable:{type(exc).__name__}; synthetic fallback disabled") from exc


def _attach_snapshot(bundle, lat, lon):
    """Attach stable content identity and compact hourly statistics."""
    rows = bundle.get("data", [])
    coordinates = {"latitude": round(float(lat), 4), "longitude": round(float(lon), 4)}
    canonical = json.dumps({"coordinates": coordinates, "hourly": rows}, sort_keys=True,
                           separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    digest = hashlib.sha256(canonical).hexdigest()
    fields = ("temperature_c", "precip_mm", "rain_mm", "snowfall_cm", "wind_kmh", "radiation_wm2")
    summary = {"hour_count": len(rows), "start_time": rows[0].get("time") if rows else None,
               "end_time": rows[-1].get("time") if rows else None}
    for field in fields:
        values = [float(row[field]) for row in rows if row.get(field) is not None]
        if values:
            summary[field] = {"count": len(values), "min": round(min(values), 3),
                              "max": round(max(values), 3), "mean": round(sum(values) / len(values), 3),
                              "sum": round(sum(values), 3)}
    metadata = dict(bundle.get("metadata", {}))
    snapshot_at = datetime.now(timezone.utc).isoformat()
    synthetic = metadata.get("synthetic") is True or metadata.get("source") == "synthetic_demo"
    provenance_status = "unavailable" if not rows else ("valid" if metadata.get("source") in {"open_meteo", "open_meteo_public"} and not synthetic and metadata.get("stale") is not True else "degraded")
    metadata.update({"snapshot_id": digest[:24], "snapshot_sha256": digest,
                     "capture_id": str(uuid.uuid4()),
                     "snapshot_at": snapshot_at,
                     "provenance_status": provenance_status,
                     "coordinates": coordinates,
                     "hourly_summary": summary})
    return {"data": rows, "metadata": metadata,
            "raw_payload_bytes": bundle.get("raw_payload_bytes")}


async def forecast_bundle(lat, lon, mode="demo"):
    """Return forecast with stable content identity and provenance."""
    return _attach_snapshot(await _forecast_bundle_raw(lat, lon, mode), lat, lon)


async def forecast(lat, lon, mode="demo"):
    """Backward-compatible rows-only adapter."""
    return (await forecast_bundle(lat, lon, mode))["data"]
