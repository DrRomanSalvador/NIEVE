"""Forecast adapters with process-local TTL caching and per-key request coalescing."""
import asyncio
import math
import os
import time
from datetime import datetime, timezone, timedelta

import httpx

_CACHE_TTL_SECONDS = 300
_cache = {}
_locks = {}
_locks_guard = asyncio.Lock()


async def forecast(lat, lon, mode="demo"):
    if mode not in ("demo", "open_meteo"):
        raise ValueError("mode must be demo or open_meteo")
    key = (round(float(lat), 4), round(float(lon), 4), mode)
    cached = _cache.get(key)
    if cached and time.monotonic() < cached[0]:
        return cached[1]
    async with _locks_guard:
        lock = _locks.setdefault(key, asyncio.Lock())
    async with lock:
        cached = _cache.get(key)
        if cached and time.monotonic() < cached[0]:
            return cached[1]
        if mode == "open_meteo":
            url = os.getenv("OPEN_METEO_BASE_URL", "https://api.open-meteo.com/v1/forecast")
            params = {
                "latitude": lat, "longitude": lon,
                "hourly": "temperature_2m,precipitation,rain,snowfall,wind_speed_10m,shortwave_radiation",
                "forecast_days": 14, "timezone": "UTC",
            }
            async with httpx.AsyncClient(timeout=25) as client:
                response = await client.get(url, params=params)
                response.raise_for_status()
                raw = response.json()["hourly"]
            result = [
                {
                    "time": stamp,
                    "temperature_c": raw["temperature_2m"][i],
                    "precip_mm": raw["precipitation"][i],
                    "rain_mm": raw["rain"][i],
                    "snowfall_cm": raw["snowfall"][i],
                    "wind_kmh": raw["wind_speed_10m"][i],
                    "radiation_wm2": raw["shortwave_radiation"][i],
                }
                for i, stamp in enumerate(raw["time"])
            ]
        else:
            now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
            result = []
            for hour in range(336):
                phase = (hour % 96) / 96 * 2 * math.pi
                temperature = -3 + 4 * math.sin(phase - math.pi / 2) - 0.025 * hour / 24
                precipitation = (1 + 1.5 * math.sin(hour / 11)) if hour % 73 < 9 else 0
                temperature += 2.5 if precipitation else 0
                result.append({
                    "time": (now + timedelta(hours=hour)).isoformat(),
                    "temperature_c": temperature,
                    "precip_mm": precipitation,
                    "rain_mm": precipitation if temperature > 1 else 0,
                    "snowfall_cm": precipitation * 1.1 if temperature <= 1 else 0,
                    "wind_kmh": 18 + 12 * abs(math.sin(hour / 17)),
                    "radiation_wm2": max(0, 180 * math.sin(phase)),
                })
        _cache[key] = (time.monotonic() + _CACHE_TTL_SECONDS, result)
        return result
