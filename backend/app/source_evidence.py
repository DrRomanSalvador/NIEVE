"""Read-only evidence fusion for prediction and alert API responses.

This module exposes persisted source snapshots as separately typed evidence layers.
It deliberately does not alter snowpack probabilities or turn regional/context
products into piste-level measurements.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any

from . import continuous_store


# Freshness limits are operational display gates, not scientific validity claims.
_SOURCE_SPECS = (
    ("aemet_station_observations", "AEMET_STATION_OBSERVATIONS", "station_observation", 90 * 60),
    ("aemet_mountain_bulletin", "AEMET_MOUNTAIN_BULLETIN", "station_snowfall_report", 36 * 3600),
    ("aemet_mountain_forecast", "AEMET_MOUNTAIN_FORECAST", "regional_forecast", 36 * 3600),
    ("aemet_daily_history", "AEMET_DAILY_HISTORY", "historical_station_context", 9 * 86400),
    ("saih_telenivometers", "SAIH_EBRO_TELENIVOMETERS", "station_snow_observation", 45 * 60),
    ("ecmwf_open_data", "ECMWF_OPEN_DATA", "numerical_weather_forecast", 18 * 3600),
    ("che_erhin_weekly", "CHE_ERHIN_WEEKLY", "regional_hydrological_model", 10 * 86400),
    ("icearagon_services", "ICEARAGON_SERVICES", "official_gis_catalogue", 30 * 86400),
    ("clms_sce_raster_ingestion", "COPERNICUS_CLMS_SCE", "satellite_snow_cover", 14 * 86400),
)

# These are deliberately visible as pending rather than silently counted as integrated.
_PENDING_LAYERS = (
    {"id": "AEMET_BPA_ARAGON", "state": "FETCHED_BY_LEGACY_PROBE_ONLY", "reason": "The keyed scheduler probe does not yet persist parsed CAAML/BPA danger fields."},
    {"id": "CLMS_GFSC_20_60M", "state": "NOT_INGESTED", "reason": "Current raster worker ingests SCE 500 m; GFSC 20/60 m is a separate product."},
    {"id": "SENTINEL_1_SAR", "state": "DISCOVERY_ONLY", "reason": "Catalogue discovery is not SAR raster acquisition, QA or persistence."},
    {"id": "SENTINEL_2_MSI", "state": "DISCOVERY_OR_PROBE_ONLY", "reason": "Scene discovery/COG probes are not a continuous resort-wide operational feed."},
    {"id": "ECMWF_AIFS_ENS", "state": "NOT_VERIFIED_AS_PRODUCTION_FEED", "reason": "The current persisted ECMWF path must not be described as a complete AIFS ensemble feed."},
    {"id": "NOAA_GFS_GEFS", "state": "PROBE_ONLY", "reason": "A public GFS availability probe is not a decoded, normalized and persisted forecast feed."},
    {"id": "METEOFRANCE_AROME", "state": "NOT_INGESTED", "reason": "No operational adapter and persisted model-cycle series are wired into the production forecast path."},
    {"id": "METEOFRANCE_SYNOP", "state": "NOT_INGESTED", "reason": "No normalized French station-observation feed is persisted."},
    {"id": "DWD_ICON", "state": "NOT_INGESTED", "reason": "No operational adapter and persisted model-cycle series are wired into the production forecast path."},
    {"id": "ERA5_LAND", "state": "HISTORICAL_PROBE_ONLY", "reason": "Historical retrieval is not yet a versioned production reanalysis store."},
    {"id": "CERRA", "state": "HISTORICAL_PROBE_ONLY", "reason": "Historical retrieval/backtest tooling is not a production reanalysis feed."},
    {"id": "NOAA_ISD", "state": "NOT_INGESTED", "reason": "No normalized ISD station archive is persisted."},
    {"id": "NSIDC_AMSR2_SWE", "state": "NOT_INGESTED", "reason": "No authenticated, decoded and persisted AMSR2 SWE product is configured."},
    {"id": "MODIS_VIIRS_LANDSAT", "state": "NOT_INGESTED", "reason": "No operational raster pipeline is configured for these products."},
    {"id": "MERRA2_EFAS_GLOFAS", "state": "NOT_INGESTED", "reason": "No normalized production adapters are configured."},
    {"id": "COPERNICUS_DEM_CNIG_MDT05", "state": "ON_DEMAND_ONLY", "reason": "Terrain endpoints exist, but a complete resort/piste terrain layer is not continuously ingested."},
)


def _valid_values(items: Any) -> list[dict]:
    if not isinstance(items, list):
        return []
    return [
        item for item in items
        if isinstance(item, dict) and item.get("value") is not None
    ]


def _summarize(source_id: str, payload: Any, resort: str) -> dict:
    payload = payload if isinstance(payload, dict) else {}
    if source_id == "AEMET_STATION_OBSERVATIONS":
        stations = payload.get("stations") if isinstance(payload.get("stations"), dict) else {}
        station = stations.get(resort) if isinstance(stations.get(resort), dict) else {}
        latest = station.get("latest_observation") if isinstance(station.get("latest_observation"), dict) else None
        return {
            "resort_station_status": station.get("status", "UNAVAILABLE"),
            "station_id": station.get("station_id"),
            "station_name": station.get("name") or station.get("station_name"),
            "elevation_m": station.get("elevation_m"),
            "observation_count": len(station.get("observations") or []),
            "latest_observed_at": latest.get("observed_at") if latest else None,
            "latest_values": ({
                "temperature_c": latest.get("temperature_c"),
                "precipitation_mm": latest.get("precipitation_mm"),
                "wind": latest.get("wind"),
                "gust": latest.get("gust"),
                "relative_humidity_pct": latest.get("relative_humidity_pct"),
                "pressure_hpa": latest.get("pressure_hpa"),
            } if latest else None),
            "measurement_support": "named AEMET station point; not piste-wide",
            "has_usable_data": bool(latest or station.get("observations")),
        }
    if source_id == "AEMET_MOUNTAIN_BULLETIN":
        observations = [
            item for item in (payload.get("observations") or [])
            if isinstance(item, dict) and item.get("resort") == resort
        ]
        return {
            "observation_count": len(observations),
            "observations": observations[:10],
            "valid_at": payload.get("valid_at"),
            "semantics": payload.get("measurement_semantics"),
            "has_usable_data": bool(observations),
        }
    if source_id == "AEMET_MOUNTAIN_FORECAST":
        return {
            "provider_status": payload.get("status"),
            "days_returned": payload.get("days_returned", 0),
            "pages_requested": payload.get("pages_requested", []),
            "scope": "regional mountain forecast; not a piste forecast",
            "has_usable_data": bool(payload.get("days_returned", 0)),
        }
    if source_id == "AEMET_DAILY_HISTORY":
        stations = payload.get("stations") if isinstance(payload.get("stations"), dict) else {}
        station = stations.get(resort) if isinstance(stations.get(resort), dict) else {}
        return {
            "days_returned": station.get("days_returned", 0),
            "station_id": station.get("station_id"),
            "scope": "historical daily station context",
            "has_usable_data": bool(station.get("days_returned", 0)),
        }
    if source_id == "SAIH_EBRO_TELENIVOMETERS":
        stations = payload.get("stations") if isinstance(payload.get("stations"), list) else []
        summary = []
        for station in stations:
            if not isinstance(station, dict):
                continue
            observations = _valid_values(station.get("observations"))
            summary.append({
                "station_id": station.get("station_id"),
                "station_name": station.get("station_name"),
                "status": station.get("status"),
                "observation_count": len(observations),
                "observations": observations[:8],
                "historical_statistics_count": len(station.get("historical_statistics") or []),
                "measurement_support": "telenivometer station point; spatial transfer to a piste is not implied",
            })
        return {"station_count": len(summary), "stations": summary,
                "has_usable_data": any(item["observation_count"] > 0 for item in summary),
                "historical_only": any(item["historical_statistics_count"] > 0 for item in summary) and not any(item["observation_count"] > 0 for item in summary)}
    if source_id == "ECMWF_OPEN_DATA":
        runs_count = int(payload.get("runs_count") or 0)
        values_count = int(payload.get("values_count") or 0)
        latest_run = payload.get("latest_run_issued_at") or payload.get("run_issued_at_utc")
        nwp_values_persisted_separately = runs_count > 0 and values_count > 0
        return {
            "provider_status": payload.get("status"),
            "run_issued_at_utc": latest_run,
            "retrieved_at_utc": payload.get("retrieved_at_utc"),
            "models": payload.get("models") or [],
            "persisted_runs_count": runs_count,
            "persisted_values_count": values_count,
            "numeric_forecast_values_in_snapshot": False,
            "nwp_values_persisted_separately": nwp_values_persisted_separately,
            "has_usable_data": nwp_values_persisted_separately or bool(latest_run or payload.get("models")),
            "note": "Numeric NWP values are persisted in the separate PostgreSQL forecast-value table; they are not assimilated into the piste snowpack model.",
        }
    if source_id == "CHE_ERHIN_WEEKLY":
        return {
            "payload_present": bool(payload),
            "has_usable_data": bool(payload),
            "scope": "regional basin/hydrological model context; not resort or piste measurement",
        }
    if source_id == "ICEARAGON_SERVICES":
        return {"payload_present": bool(payload), "has_usable_data": bool(payload), "scope": "official GIS service catalogue"}
    if source_id == "COPERNICUS_CLMS_SCE":
        assets = payload.get("assets") if isinstance(payload.get("assets"), list) else []
        return {
            "asset_count": len(assets),
            "dates_processed": payload.get("dates_processed") or [],
            "freshness_status": payload.get("freshness_status"),
            "catalogue_latest_acquisition_date": payload.get("catalogue_latest_acquisition_date"),
            "scope": "500 m snow-cover extent; not snow depth or SWE",
            "limitations": payload.get("limitations") or [],
            "has_usable_data": bool(assets),
        }
    return {"payload_present": bool(payload)}


def _state(snapshot: dict | None, max_age_seconds: int, summary: dict) -> str:
    if snapshot is None:
        return "NOT_INGESTED"
    status = str(snapshot.get("status") or "UNKNOWN").upper()
    age = snapshot.get("age_seconds")
    if status in {"DISABLED", "UNCONFIGURED", "AUTH_REQUIRED", "BLOCKED", "UNAVAILABLE"}:
        return status
    last_success_at = snapshot.get("last_success_at")
    if last_success_at:
        try:
            last_success = datetime.fromisoformat(str(last_success_at).replace("Z", "+00:00"))
            if last_success.tzinfo is None:
                last_success = last_success.replace(tzinfo=timezone.utc)
            success_age = max(0.0, (datetime.now(timezone.utc) - last_success).total_seconds())
        except (TypeError, ValueError):
            success_age = None
        if success_age is not None and success_age > max_age_seconds:
            return "STALE"
    elif isinstance(age, (int, float)) and age > max_age_seconds:
        return "STALE"
    if status in {"STALE_DATA", "STALE_DEGRADED"}:
        return "STALE"
    if status in {"ERROR", "UNKNOWN"}:
        return "DEGRADED"
    if (summary.get("numeric_forecast_values_in_snapshot") is False
            and not summary.get("nwp_values_persisted_separately")):
        return "METADATA_ONLY"
    if summary.get("has_usable_data") is False:
        return "HISTORICAL_ONLY" if summary.get("historical_only") else "NO_USABLE_DATA"
    if status not in {"ONLINE", "NO_NEW_SCENE", "DEGRADED", "DEGRADED_LAST_SUCCESS"}:
        return status
    if summary.get("observation_count") == 0 and summary.get("asset_count") == 0:
        if summary.get("numeric_forecast_values_in_snapshot") is False:
            return "METADATA_ONLY"
        if summary.get("payload_present") is False:
            return "NO_PAYLOAD"
    if status in {"DEGRADED", "DEGRADED_LAST_SUCCESS"}:
        return "DEGRADED"
    return "AVAILABLE"


async def load_source_evidence(resort: str) -> dict:
    """Load persisted evidence snapshots without changing model output or DB state."""
    if resort not in {"formigal", "panticosa"}:
        raise ValueError("unsupported_resort")
    async def read_one(key: str, max_age_seconds: int):
        try:
            return await asyncio.to_thread(
                continuous_store.get, key, max_age_seconds=max_age_seconds, allow_last_success=True
            )
        except Exception as exc:
            return {"_read_error": type(exc).__name__}

    snapshots = await asyncio.gather(*(read_one(spec[0], spec[3]) for spec in _SOURCE_SPECS))
    sources = []
    for (store_key, source_id, category, max_age), snapshot in zip(_SOURCE_SPECS, snapshots):
        if isinstance(snapshot, dict) and snapshot.get("_read_error"):
            sources.append({
                "id": source_id, "store_key": store_key, "category": category,
                "status": "STORE_UNAVAILABLE", "error_type": snapshot["_read_error"],
                "freshness_limit_seconds": max_age, "numeric_model_input": False,
            })
            continue
        if snapshot is None:
            sources.append({
                "id": source_id, "store_key": store_key, "category": category,
                "status": "NOT_INGESTED", "fetched_at": None, "age_seconds": None,
                "freshness_limit_seconds": max_age, "numeric_model_input": False,
            })
            continue
        payload = snapshot.get("payload")
        summary = _summarize(source_id, payload, resort)
        state = _state(snapshot, max_age, summary)
        sources.append({
            "id": source_id, "store_key": store_key, "category": category,
            "status": state,
            "provider_status": snapshot.get("status"),
            "fetched_at": snapshot.get("fetched_at"),
            "last_success_at": snapshot.get("last_success_at"),
            "age_seconds": snapshot.get("age_seconds"),
            "freshness_limit_seconds": max_age,
            "source_url": snapshot.get("source_url"),
            "summary": summary,
            "numeric_model_input": False,
        })
    return {
        "resort": resort,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "integration_semantics": "Evidence is exposed as provenance-bearing context. It is not automatically assimilated into the snowpack model or converted into piste-level measurements.",
        "sources": sources,
        "pending_layers": list(_PENDING_LAYERS),
    }
