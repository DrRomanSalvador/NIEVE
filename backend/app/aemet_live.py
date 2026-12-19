"""AEMET OpenData live observations and official forecast products.

All calls use the free OpenData API and the owner-provided API key. Products retain
their native temporal/spatial semantics; daily forecasts and station observations
are never expanded into synthetic hourly forcing for the snow model.
"""
from __future__ import annotations

import copy
import json
import os
import re
from urllib.parse import urlparse
import time
from datetime import datetime, timezone

import httpx

BASE_URL = "https://opendata.aemet.es/opendata/api"
AEMET_HOST = "opendata.aemet.es"


async def _metadata_then_data(path: str, api_key: str):
    headers = {"User-Agent": "NivoFusion-Pyrenees (AEMET OpenData)", "api_key": api_key}
    async with httpx.AsyncClient(timeout=httpx.Timeout(20.0, connect=6.0),
                                 follow_redirects=False, headers=headers) as client:
        response = await client.get(f"{BASE_URL}/{path}")
        response.raise_for_status()
        metadata = json.loads(response.content.decode("iso-8859-15"))
        data_url = str(metadata.get("datos") or "")
        parsed = urlparse(data_url)
        if metadata.get("estado") not in (200, 1) or parsed.scheme != "https" or parsed.hostname != AEMET_HOST:
            raise ValueError("aemet_metadata_or_data_url_invalid")
        data_response = await client.get(data_url)
        data_response.raise_for_status()
        if len(data_response.content) > 20 * 1024 * 1024:
            raise ValueError("aemet_response_oversized")
        data = json.loads(data_response.content.decode("iso-8859-15"))
    if not isinstance(data, (list, dict)):
        raise ValueError("aemet_product_payload_invalid")
    return metadata, data

CACHE_TTL_SECONDS = 60
_cache: dict[str, tuple[float, dict]] = {}


def _api_key() -> str:
    value = os.getenv("AEMET_OPEN_DATA_API_KEY", "").strip()
    if not value:
        raise RuntimeError("aemet_open_data_api_key_not_configured")
    return value


def _number(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        result = float(str(value).replace(",", "."))
    except (TypeError, ValueError, OverflowError):
        return None
    return result if result == result and abs(result) != float("inf") else None


def _parse_aware_utc(value):
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(timezone.utc)


def observation_freshness(observed_at: str | None, *, now: datetime | None = None) -> dict:
    """STALE only when an explicitly timezone-aware timestamp proves age > 2 h."""
    valid_time = _parse_aware_utc(observed_at)
    if valid_time is None:
        return {"quality": "TIMEZONE_OR_TIMESTAMP_UNKNOWN", "valid_time_utc": None, "age_hours": None}
    reference = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    age_hours = (reference - valid_time).total_seconds() / 3600
    if age_hours > 2:
        quality = "STALE"
    elif age_hours < -0.25:
        quality = "FUTURE_TIMESTAMP"
    else:
        quality = "FRESH"
    return {"quality": quality, "valid_time_utc": valid_time.isoformat(), "age_hours": age_hours}


def normalize_station_observation(item: dict, *, now: datetime | None = None) -> dict:
    """Normalize station values; timezone-naive timestamps remain unverified."""
    if not isinstance(item, dict):
        raise ValueError("aemet_observation_record_invalid")
    freshness = observation_freshness(item.get("fint"), now=now)
    return {
        "source_id": "AEMET_OPEN_DATA",
        "data_type": "STATION_OBSERVATION",
        "station_id": item.get("idema"),
        "station_name": item.get("ubi") or item.get("nombre"),
        "province": item.get("provincia"),
        "observed_at": item.get("fint"),
        **freshness,
        "latitude": _number(item.get("lat")),
        "longitude": _number(item.get("lon")),
        "station_elevation_m": _number(item.get("alt")),
        "temperature_c": _number(item.get("ta")),
        "temperature_mean_c": _number(item.get("tmed")),
        "temperature_min_c": _number(item.get("tmin")),
        "temperature_max_c": _number(item.get("tmax")),
        "precipitation_mm": _number(item.get("prec")),
        "wind_speed_ms": _number(item.get("vv")),
        "wind_gust_ms": _number(item.get("vmax")),
        "wind_direction_deg": _number(item.get("dv")),
        "relative_humidity_pct": _number(item.get("hr")),
        "pressure_hpa": _number(item.get("pres")),
        "raw": copy.deepcopy(item),
        "missing_values_remain_null": True,
    }


async def _cached_product(cache_key: str, path: str) -> dict:
    now = time.monotonic()
    cached = _cache.get(cache_key)
    if cached and now < cached[0]:
        result = copy.deepcopy(cached[1])
        result["served_from_cache"] = True
        return result
    try:
        metadata, data = await _metadata_then_data(path, api_key=_api_key())
        if not isinstance(data, (list, dict)):
            raise ValueError("aemet_product_payload_invalid")
        result = {
            "status": "AVAILABLE" if (bool(data) if isinstance(data, (list, dict)) else False) else "EMPTY",
            "source_id": "AEMET_OPEN_DATA",
            "source_owner": "Agencia Estatal de Meteorología",
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "metadata_state": metadata.get("estado"),
            "data": data,
            "served_from_cache": False,
            "attribution": "Fuente: Agencia Estatal de Meteorología (AEMET).",
        }
        if result["status"] == "AVAILABLE":
            _cache[cache_key] = (time.monotonic() + CACHE_TTL_SECONDS, copy.deepcopy(result))
        return result
    except (httpx.HTTPError, RuntimeError, ValueError) as exc:
        return {
            "status": "UNAVAILABLE",
            "source_id": "AEMET_OPEN_DATA",
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "error_code": type(exc).__name__ if not isinstance(exc, RuntimeError) else str(exc),
            "data": None,
            "served_from_cache": False,
            "attribution": "Fuente: Agencia Estatal de Meteorología (AEMET).",
        }


async def fetch_aemet_live_observations(station_id: str | None = None, *, force_refresh: bool = False) -> dict:
    """Latest conventional observations, all stations or one official IDEMA code."""
    station = (station_id or "").strip().upper()
    if station and not re.fullmatch(r"[A-Z0-9]{3,8}", station):
        raise ValueError("aemet_station_id_invalid")
    path = "observacion/convencional/todas" if not station else f"observacion/convencional/datos/estacion/{station}"
    key = f"observations:{station or 'all'}"
    if force_refresh:
        _cache.pop(key, None)
    product = await _cached_product(key, path)
    raw = product.get("data")
    if product.get("status") != "AVAILABLE" or not isinstance(raw, list):
        return {**product, "observations": [], "observations_returned": 0,
                "measurement_semantics": "Latest AEMET conventional station observations; not piste-level measurements."}
    observations = [normalize_station_observation(row) for row in raw if isinstance(row, dict)]
    if station:
        observations = [row for row in observations if str(row.get("station_id") or "").upper() == station]
    return {
        **{k: v for k, v in product.items() if k != "data"},
        "observations": observations,
        "observations_returned": len(observations),
        "station_filter": station or None,
        "measurement_semantics": "AEMET station observations; timestamps and station locations are preserved. No interpolation to ski pistes.",
        "update_semantics": "AEMET OpenData conventional observation product; upstream update cadence is source-controlled.",
    }


def _validate_municipality_id(value: str) -> str:
    result = str(value or "").strip()
    if not re.fullmatch(r"\d{5}", result):
        raise ValueError("aemet_municipality_id_must_be_five_digits")
    return result


def _validate_area(value: str) -> str:
    result = str(value or "").strip().lower()
    if not re.fullmatch(r"[a-z0-9_-]{2,16}", result):
        raise ValueError("aemet_area_code_invalid")
    return result


async def fetch_aemet_municipal_forecast(municipality_id: str, *, hourly: bool = False, force_refresh: bool = False) -> dict:
    """Official daily or hourly municipal forecast, returned in source-native structure."""
    municipality = _validate_municipality_id(municipality_id)
    product = "horaria" if hourly else "diaria"
    key = f"forecast:{product}:{municipality}"
    if force_refresh:
        _cache.pop(key, None)
    result = await _cached_product(key, f"prediccion/especifica/municipio/{product}/{municipality}")
    result.update({
        "municipality_id": municipality,
        "forecast_product": f"municipal_{product}",
        "data_type": "FORECAST",
        "measurement_semantics": "AEMET official municipal forecast; not a station observation and not a piste-specific forecast.",
    })
    return result


async def fetch_aemet_nivological_forecast(area: str, *, force_refresh: bool = False) -> dict:
    """Official AEMET nivological forecast product, without converting narrative to numbers."""
    area_code = _validate_area(area)
    key = f"nivological:{area_code}"
    if force_refresh:
        _cache.pop(key, None)
    result = await _cached_product(key, f"prediccion/especifica/nivologica/{area_code}")
    result.update({
        "area": area_code,
        "forecast_product": "official_nivological_forecast",
        "data_type": "NIVOLOGICAL_FORECAST",
        "measurement_semantics": "Official AEMET nivological forecast. Narrative/classes are not converted into numeric snow depth or hourly weather forcing.",
    })
    return result
