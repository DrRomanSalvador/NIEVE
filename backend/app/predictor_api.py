"""Read-only, source-separated resort forecast API."""
from __future__ import annotations

from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException, Query

from .aemet_live import fetch_aemet_live_observations, fetch_aemet_municipal_forecast
from .weather_provider_adapters import AifsOpenDataAdapter

router = APIRouter()

# AEMET station coordinates and municipality IDs are source references, not
# piste centroids. AIFS samples the nearest 0.25-degree grid node to the station.
STATIONS = {
    "formigal": {
        "station": "formigal", "aemet_station_id": "9445L",
        "municipality_id": "22204",
        "latitude": 42.7625, "longitude": -0.3927778, "station_elevation_m": 1800,
    },
    "panticosa": {
        "station": "panticosa", "aemet_station_id": "9451F",
        "municipality_id": "22170",
        "latitude": 42.7044444, "longitude": -0.2752778, "station_elevation_m": 1850,
    },
}

def _unavailable(source: str, reason: str) -> dict:
    return {"source": source, "status": "NO_DISPONIBLE", "data": None, "reason": reason}

def _aemet_observation_rows(observations: list[dict]) -> list[dict]:
    fields = {
        "temperature_c": ("temperature", "degC"),
        "temperature_mean_c": ("temperature_mean", "degC"),
        "temperature_min_c": ("temperature_min", "degC"),
        "temperature_max_c": ("temperature_max", "degC"),
        "precipitation_mm": ("precipitation", "mm"),
        "wind_speed_ms": ("wind_speed", "m_s-1"),
        "wind_gust_ms": ("wind_gust", "m_s-1"),
        "wind_direction_deg": ("wind_direction", "degree"),
        "relative_humidity_pct": ("relative_humidity", "%"),
        "pressure_hpa": ("pressure", "hPa"),
    }
    rows = []
    for observation in observations:
        for field, (variable, unit) in fields.items():
            value = observation.get(field)
            if value is None:
                continue
            rows.append({
                "source": "AEMET_OPEN_DATA", "variable": variable,
                "value": value, "unit": unit, "data_type": "OBSERVATION",
                "valid_time": observation.get("valid_time_utc"),
                "source_time": observation.get("observed_at"),
                "lead_time_hours": None, "quality": observation.get("quality", "UNKNOWN"),
                "station_id": observation.get("station_id"),
            })
    return rows

async def build_station_forecast(station: str, *, aifs_adapter=None) -> dict:
    key = str(station or "").strip().lower()
    config = STATIONS.get(key)
    if config is None:
        raise HTTPException(status_code=404, detail="station must be formigal or panticosa")
    generated = datetime.now(timezone.utc).isoformat()
    sources = {}
    forecast_rows = []

    adapter = aifs_adapter or AifsOpenDataAdapter()
    try:
        result = await adapter.forecast(
            latitude=config["latitude"], longitude=config["longitude"],
        )
        payload = result.data if hasattr(result, "data") else result.get("data")
        forecast_rows = (payload or {}).get("rows") or []
        if not forecast_rows:
            sources["ECMWF_AIFS_SINGLE"] = _unavailable("ECMWF_AIFS_SINGLE", "empty_normalized_forecast")
        else:
            sources["ECMWF_AIFS_SINGLE"] = {
                "source": "ECMWF_AIFS_SINGLE", "status": "AVAILABLE",
                "data_type": "FORECAST", "run_issued_at_utc": payload.get("run_issued_at_utc"),
                "grid_resolution_degrees": payload.get("grid_resolution_degrees"),
                "attribution": payload.get("attribution"),
                "steps": len({row.get("lead_time_hours") for row in forecast_rows}),
                "rows": len(forecast_rows),
            }
    except Exception as exc:
        sources["ECMWF_AIFS_SINGLE"] = _unavailable("ECMWF_AIFS_SINGLE", type(exc).__name__)

    observations = await fetch_aemet_live_observations(config["aemet_station_id"])
    if observations.get("status") == "AVAILABLE" and observations.get("observations"):
        sources["AEMET_OBSERVATION"] = {
            "source": "AEMET_OPEN_DATA", "status": "AVAILABLE",
            "data_type": "STATION_OBSERVATION",
            "station_id": config["aemet_station_id"],
            "observations": observations["observations"],
            "rows": _aemet_observation_rows(observations["observations"]),
            "attribution": observations.get("attribution"),
        }
    else:
        sources["AEMET_OBSERVATION"] = _unavailable(
            "AEMET_OPEN_DATA", observations.get("error_code") or "no_observation_for_station",
        )

    municipal = await fetch_aemet_municipal_forecast(config["municipality_id"], hourly=True)
    if municipal.get("status") == "AVAILABLE":
        sources["AEMET_MUNICIPAL_HOURLY"] = {
            "source": "AEMET_OPEN_DATA", "status": "AVAILABLE",
            "data_type": "OFFICIAL_MUNICIPAL_FORECAST",
            "normalization_status": "SOURCE_NATIVE_UNNORMALIZED",
            "municipality_id": config["municipality_id"],
            "data": municipal.get("data"),
            "attribution": municipal.get("attribution"),
            "semantics": "AEMET municipality forecast; separate from AIFS and not a piste observation.",
        }
    else:
        sources["AEMET_MUNICIPAL_HOURLY"] = _unavailable(
            "AEMET_OPEN_DATA", municipal.get("error_code") or "municipal_forecast_unavailable",
        )

    sources["COPERNICUS_CLMS"] = _unavailable(
        "COPERNICUS_CLMS", "resort_station_pixel_coverage_not_verified_for_this_station",
    )
    sources["ERA5_LAND_CERRA"] = _unavailable(
        "ERA5_LAND_CERRA", "historical_reanalysis_adapter_not_integrated",
    )
    return {
        "station": key, "station_reference": config,
        "generated_at": generated, "sources": sources, "forecast": forecast_rows,
        "source_separation": "AIFS forecast and AEMET observations/municipal forecast are not merged or calibrated.",
        "interpolation": "none",
    }

@router.get("/api/forecast")
async def station_forecast(station: str = Query(..., pattern="^(formigal|panticosa)$")):
    return await build_station_forecast(station)
