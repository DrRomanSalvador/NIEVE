"""AEMET OpenData historical daily climatology adapter.

The API requires an owner-provided API key. It returns meteorological/climatological
station variables, not snow depth. Station identity must be resolved from AEMET's
official inventory; no station IDs are guessed.
"""
from __future__ import annotations

import asyncio
import copy
import json
import os
import time
from datetime import date, datetime, timezone
from urllib.parse import urlparse

import httpx

BASE_URL = "https://opendata.aemet.es/opendata/api"
HOST = "opendata.aemet.es"
TIMEOUT = httpx.Timeout(20.0, connect=6.0)
MAX_DAYS = 366
MAX_RESPONSE_BYTES = 20 * 1024 * 1024
CACHE_TTL = 3600
_inventory_cache: tuple[float, dict] | None = None
_series_cache: dict[str, tuple[float, dict]] = {}
_lock = asyncio.Lock()


def _configured_api_key() -> str:
    """Prefer the explicit OpenData name; fall back to the existing Railway secret name."""
    return (
        os.getenv("AEMET_OPEN_DATA_API_KEY", "").strip()
        or os.getenv("AEMET_API_KEY", "").strip()
    )


def validate_daily_query(station_id: str, start_date: str, end_date: str) -> tuple[str, str, str]:
    station = str(station_id or "").strip().upper()
    if not station or len(station) > 12 or not station.replace("-", "").isalnum():
        raise ValueError("aemet_station_id_invalid")
    try:
        start = date.fromisoformat(start_date)
        end = date.fromisoformat(end_date)
    except ValueError as exc:
        raise ValueError("dates_must_use_iso_yyyy_mm_dd") from exc
    if end < start:
        raise ValueError("end_date_must_not_precede_start_date")
    if (end - start).days > MAX_DAYS:
        raise ValueError(f"aemet_daily_range_exceeds_{MAX_DAYS}_days")
    return station, start.isoformat(), end.isoformat()


def _metadata_url(payload: dict) -> str:
    if not isinstance(payload, dict) or payload.get("estado") not in (200, 1):
        raise ValueError("aemet_metadata_response_not_successful")
    value = str(payload.get("datos") or "")
    parsed = urlparse(value)
    if parsed.scheme != "https" or parsed.hostname != HOST:
        raise ValueError("aemet_data_url_host_rejected")
    return value


def _decode_json_response(response: httpx.Response) -> dict | list:
    try:
        return response.json()
    except UnicodeDecodeError:
        # AEMET's legacy station inventory can contain ISO-8859-1 bytes despite
        # being served as JSON. Decode those bytes explicitly instead of
        # failing the entire inventory on Spanish station names.
        try:
            return json.loads(response.content.decode("latin-1"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("aemet_json_encoding_invalid") from exc


async def _fetch_json(client: httpx.AsyncClient, url: str, *, params: dict | None = None) -> dict | list:
    response = await client.get(url, params=params)
    response.raise_for_status()
    if len(response.content) > MAX_RESPONSE_BYTES:
        raise ValueError("aemet_response_oversized")
    return _decode_json_response(response)


async def _metadata_then_data(path: str, *, api_key: str, params: dict | None = None) -> tuple[dict, list | dict]:
    async with httpx.AsyncClient(
        timeout=TIMEOUT,
        follow_redirects=False,
        headers={"User-Agent": "NivoFusion-Pyrenees/0.6.1 (AEMET public OpenData)", "api_key": api_key},
    ) as client:
        metadata = await _fetch_json(
            client, f"{BASE_URL}/{path}", params=params,
        )
        data_url = _metadata_url(metadata)
        data = await _fetch_json(client, data_url)
    if not isinstance(data, (list, dict)):
        raise ValueError("aemet_data_payload_invalid")
    return metadata, data


async def fetch_aemet_station_inventory(*, force_refresh: bool = False) -> dict:
    global _inventory_cache
    api_key = _configured_api_key()
    if not api_key:
        return {
            "status": "LISTA_SIN_CLAVE",
            "source_id": "AEMET_OPEN_DATA",
            "api_key_required": True,
            "required_environment_variable": "AEMET_OPEN_DATA_API_KEY or AEMET_API_KEY",
            "stations": [],
            "notice": "AEMET OpenData station inventory requires an owner-provided API key. No station identifiers are inferred.",
        }
    now = time.monotonic()
    if not force_refresh and _inventory_cache and now < _inventory_cache[0]:
        result = copy.deepcopy(_inventory_cache[1])
        result["served_from_cache"] = True
        return result
    async with _lock:
        try:
            metadata, data = await _metadata_then_data("valores/climatologicos/inventarioestaciones/todasestaciones", api_key=api_key)
            if not isinstance(data, list):
                raise ValueError("aemet_station_inventory_not_array")
            stations = []
            for item in data:
                if not isinstance(item, dict):
                    continue
                stations.append({
                    "station_id": item.get("indicativo"),
                    "name": item.get("nombre"),
                    "province": item.get("provincia"),
                    "latitude": item.get("latitud"),
                    "longitude": item.get("longitud"),
                    "elevation_m": item.get("altitud"),
                    "source_id": "AEMET_OPEN_DATA",
                    "measurement_support": "AEMET_OFFICIAL_STATION_INVENTORY",
                })
            result = {
                "status": "AVAILABLE",
                "source_id": "AEMET_OPEN_DATA",
                "source_owner": "Agencia Estatal de Meteorología",
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
                "stations_returned": len(stations),
                "stations": stations,
                "metadata_state": metadata.get("estado"),
                "notice": "Inventory metadata only. A station is not assumed to be Formigal-Sarrios or Panticosa-Petrosos without an exact official match.",
                "served_from_cache": False,
            }
            _inventory_cache = (time.monotonic() + CACHE_TTL, copy.deepcopy(result))
            return result
        except (httpx.HTTPError, ValueError) as exc:
            return {
                "status": "UNAVAILABLE",
                "source_id": "AEMET_OPEN_DATA",
                "error_code": type(exc).__name__,
                "upstream_status_code": exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else None,
                "stations": [],
                "notice": "AEMET station inventory could not be fetched or validated; no station IDs were inferred.",
            }


async def fetch_aemet_daily_climatology(
    station_id: str, start_date: str, end_date: str, *, force_refresh: bool = False
) -> dict:
    station, start, end = validate_daily_query(station_id, start_date, end_date)
    api_key = _configured_api_key()
    if not api_key:
        return {
            "status": "LISTA_SIN_CLAVE",
            "source_id": "AEMET_OPEN_DATA",
            "station_id": station,
            "start_date": start,
            "end_date": end,
            "api_key_required": True,
            "required_environment_variable": "AEMET_OPEN_DATA_API_KEY or AEMET_API_KEY",
            "observations": [],
            "notice": "AEMET daily climatological history requires an owner-provided API key and a station ID confirmed in the official inventory. These variables are meteorological context, not snow-depth observations.",
        }
    key = f"{station}:{start}:{end}"
    now = time.monotonic()
    cached = _series_cache.get(key)
    if not force_refresh and cached and now < cached[0]:
        result = copy.deepcopy(cached[1])
        result["served_from_cache"] = True
        return result
    async with _lock:
        try:
            metadata, data = await _metadata_then_data(
                f"valores/climatologicos/diarios/datos/fechaini/{start}T00:00:00UTC/fechafin/{end}T23:59:59UTC/estacion/{station}",
                api_key=api_key,
            )
            if not isinstance(data, list):
                raise ValueError("aemet_daily_climatology_not_array")
            observations = []
            for item in data:
                if not isinstance(item, dict):
                    continue
                observations.append({
                    "date": item.get("fecha"),
                    "station_id": item.get("indicativo") or station,
                    "variables": {key: value for key, value in item.items() if key not in {"fecha", "indicativo"}},
                    "source_id": "AEMET_OPEN_DATA",
                    "measurement_support": "AEMET_OFFICIAL_STATION_DAILY",
                    "semantics": "DAILY_CLIMATOLOGICAL_WEATHER_OBSERVATION",
                })
            result = {
                "status": "AVAILABLE",
                "source_id": "AEMET_OPEN_DATA",
                "source_owner": "Agencia Estatal de Meteorología",
                "station_id": station,
                "start_date": start,
                "end_date": end,
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
                "observations_returned": len(observations),
                "observations": observations,
                "metadata_state": metadata.get("estado"),
                "measurement_semantics": "Daily station climatology. Not snow depth, snow water equivalent or piste condition.",
                "served_from_cache": False,
            }
            _series_cache[key] = (time.monotonic() + CACHE_TTL, copy.deepcopy(result))
            return result
        except (httpx.HTTPError, ValueError) as exc:
            return {
                "status": "UNAVAILABLE",
                "source_id": "AEMET_OPEN_DATA",
                "station_id": station,
                "start_date": start,
                "end_date": end,
                "error_code": type(exc).__name__,
                "upstream_status_code": exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else None,
                "observations": [],
                "notice": "AEMET daily series could not be fetched or validated; no observations were imputed.",
            }
