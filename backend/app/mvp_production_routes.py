"""Production MVP API routes backed by PostgreSQL continuous snapshots."""
from __future__ import annotations

import hmac
import os
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Header, HTTPException, Query
from fastapi.responses import JSONResponse

router = APIRouter(tags=["mvp-production"])


def _no_store(payload: dict[str, Any]) -> JSONResponse:
    return JSONResponse(content=payload, headers={"Cache-Control": "no-store"})


def _require_admin(authorization: str | None) -> None:
    expected = os.getenv("INGESTION_ADMIN_TOKEN", "").strip()
    if len(expected) < 32:
        raise HTTPException(status_code=503, detail="ingestion_admin_token_not_configured")
    scheme, separator, supplied = (authorization or "").partition(" ")
    if (
        scheme.lower() != "bearer"
        or not separator
        or not supplied.strip()
        or not hmac.compare_digest(supplied.strip(), expected)
    ):
        raise HTTPException(status_code=401, detail="unauthorized")


@router.get("/api/realtime/situation")
async def realtime_situation():
    from .realtime_situation import build_realtime_situation
    return _no_store(build_realtime_situation())




def _current_snowmaking_screen(weather: dict[str, Any]) -> dict[str, Any]:
    """Evaluate only the latest AEMET station observation; never invent a future window."""
    from .downscale import wet_bulb_temperature_c
    temperature = weather.get("temperature_c")
    humidity = weather.get("relative_humidity_pct")
    pressure = weather.get("pressure_hpa")
    elevation = weather.get("elevation_m")
    observed_at = weather.get("observed_at")
    base = {
        "source_id": "AEMET_HOURLY_STATION_OBSERVATIONS",
        "source_url": weather.get("source_url"),
        "observed_at": observed_at,
        "station_elevation_m": elevation,
        "pressure_reference": "measured_station_pressure_at_station_elevation",
        "threshold_wet_bulb_c": -2.0,
        "threshold_semantics": "configurable screening threshold; actual machine limits may differ",
        "future_window_status": "UNAVAILABLE_AEMET_MOUNTAIN_FORECAST_IS_DAILY",
        "forecast_resolution": "daily_regional_narrative_not_hourly",
    }
    if weather.get("status") not in {"AVAILABLE", "STALE"}:
        return {**base, "status": "UNAVAILABLE_STATION_OBSERVATION",
                "wet_bulb_temperature_c": None, "suitable_for_snowmaking": None}
    if any(value is None for value in (temperature, humidity, pressure, elevation, observed_at)):
        return {**base, "status": "UNAVAILABLE_REQUIRED_MEASUREMENTS_MISSING",
                "wet_bulb_temperature_c": None, "suitable_for_snowmaking": None}
    try:
        wet_bulb = wet_bulb_temperature_c(temperature, humidity, pressure)
    except ValueError:
        return {**base, "status": "UNAVAILABLE_INVALID_MEASUREMENTS",
                "wet_bulb_temperature_c": None, "suitable_for_snowmaking": None}
    return {
        **base,
        "status": "STALE_CURRENT_OBSERVATION" if weather.get("status") == "STALE" else "CURRENT_OBSERVATION_ONLY",
        "air_temperature_c": temperature,
        "relative_humidity_pct": humidity,
        "station_pressure_hpa": pressure,
        "wet_bulb_temperature_c": round(wet_bulb, 2),
        "screening_threshold_met": wet_bulb <= -2.0,
        "suitable_for_snowmaking": None,
        "operational_decision": "NOT_PROVIDED",
        "forecast_window": None,
        "limitations": [
            "current AEMET station observation only; not a forecast window",
            "station point is not every piste or snowmaking nozzle",
            "screening threshold is not a guarantee of production or machine performance",
            "station pressure is measured at station elevation; no sea-level pressure substitution",
        ],
    }


@router.get("/api/pilot/live-aramon")
async def live_aramon_pilot_status():
    """Single provenance-first pilot status; unlicensed operator data stays link-only."""
    from . import continuous_store

    try:
        forecast = continuous_store.get("aemet_mountain_forecast", max_age_seconds=12 * 60 * 60)
        snow = continuous_store.get("aemet_mountain_bulletin", max_age_seconds=36 * 60 * 60)
        station_weather = continuous_store.get("aemet_station_observations", max_age_seconds=2 * 60 * 60)
        daily_history = continuous_store.get("aemet_daily_history", max_age_seconds=24 * 60 * 60)
        sources = continuous_store.snapshot()
    except Exception as exc:
        raise HTTPException(status_code=503, detail="pilot_postgres_store_unavailable") from exc

    forecast_payload = (forecast or {}).get("payload") or (forecast or {}).get("last_success_payload")
    snow_payload = (snow or {}).get("payload") or (snow or {}).get("last_success_payload")
    observations = (snow_payload or {}).get("observations") or []
    station_payload = (station_weather or {}).get("payload") or (station_weather or {}).get("last_success_payload") or {}
    station_rows = station_payload.get("stations") or {}
    daily_history_payload = (daily_history or {}).get("payload") or (daily_history or {}).get("last_success_payload") or {}
    daily_history_stations = daily_history_payload.get("stations") or {}
    snow_depth_by_resort = {}
    for item in observations:
        resort = item.get("resort")
        if resort not in {"formigal", "panticosa"} or item.get("variable") != "snow_depth":
            continue
        provider_status = (snow or {}).get("status")
        payload_status = (snow_payload or {}).get("status")
        is_stale = provider_status in {"STALE", "DEGRADED_LAST_SUCCESS"} or payload_status == "STALE"
        is_available = provider_status in {"ONLINE", "DEGRADED"} and payload_status == "AVAILABLE"
        snow_depth_by_resort[resort] = {
            "status": "STALE" if is_stale else ("AVAILABLE" if is_available else "UNAVAILABLE"),
            "variable": "snow_depth",
            "value_cm": item.get("value_cm"),
            "value_semantics": item.get("value_semantics"),
            "valid_at": item.get("valid_at"),
            "support": item.get("measurement_support"),
            "source_url": item.get("source_url"),
            "fetched_at": (snow or {}).get("last_success_at") or (snow or {}).get("fetched_at"),
            "age_seconds": (snow or {}).get("age_seconds"),
            "observation_age_seconds": (snow_payload or {}).get("observation_age_seconds"),
        }

    resorts = {}
    for resort in ("formigal", "panticosa"):
        station = station_rows.get(resort) or {}
        latest_weather = station.get("latest_observation") or {}
        weather_status = station.get("status", "NOT_AVAILABLE")
        if weather_status == "AVAILABLE" and (station_weather or {}).get("status") == "DEGRADED_LAST_SUCCESS":
            weather_status = "STALE"
        observation_age_seconds = None
        observed_at = latest_weather.get("observed_at")
        if observed_at:
            try:
                observed_dt = datetime.fromisoformat(str(observed_at).replace("Z", "+00:00"))
                if observed_dt.tzinfo is None or observed_dt.utcoffset() is None:
                    weather_status = "UNVERIFIED_TIMESTAMP"
                else:
                    observation_age_seconds = (datetime.now(timezone.utc) - observed_dt.astimezone(timezone.utc)).total_seconds()
                    if observation_age_seconds < -300:
                        weather_status = "UNVERIFIED_TIMESTAMP"
                    elif observation_age_seconds > 2 * 60 * 60 and weather_status == "AVAILABLE":
                        weather_status = "STALE"
                    observation_age_seconds = max(0.0, observation_age_seconds)
            except (TypeError, ValueError):
                weather_status = "UNVERIFIED_TIMESTAMP"
        elif weather_status == "AVAILABLE":
            weather_status = "UNVERIFIED_TIMESTAMP"
        weather_current = {
            "status": weather_status,
            "observation_age_seconds": observation_age_seconds,
            "station_id": station.get("station_id"),
            "station_name": station.get("station_name"),
            "elevation_m": station.get("elevation_m"),
            "latitude": station.get("latitude"),
            "longitude": station.get("longitude"),
            "observed_at": latest_weather.get("observed_at"),
            "fetched_at": (station_weather or {}).get("last_success_at") or (station_weather or {}).get("fetched_at"),
            "age_seconds": (station_weather or {}).get("age_seconds"),
            "temperature_c": latest_weather.get("temperature_c"),
            "wind": latest_weather.get("wind"),
            "gust": latest_weather.get("gust"),
            "precipitation_mm": latest_weather.get("precipitation_mm"),
            "pressure_hpa": latest_weather.get("pressure_hpa"),
            "relative_humidity_pct": latest_weather.get("relative_humidity_pct"),
            "source_url": station.get("source_url"),
        }
        snowmaking_current = _current_snowmaking_screen(weather_current)
        station_history = daily_history_stations.get(resort) or {}
        history_rows = station_history.get("observations") or []
        history_status = "NOT_AVAILABLE" if not history_rows else (
            "STALE" if (daily_history or {}).get("status") == "DEGRADED_LAST_SUCCESS" else station_history.get("status", "AVAILABLE")
        )
        history_7d = {
            "status": history_status,
            "temporal_resolution": "daily",
            "days_returned": len(history_rows),
            "observations": history_rows,
            "station_id": station_history.get("station_id"),
            "source_url": station_history.get("source_url") or (daily_history or {}).get("source_url"),
            "fetched_at": (daily_history or {}).get("last_success_at") or (daily_history or {}).get("fetched_at"),
            "attribution": daily_history_payload.get("attribution"),
            "license_reference": daily_history_payload.get("license_reference"),
            "limitations": daily_history_payload.get("limitations") or [],
        }
        resorts[resort] = {
            "official_part": {
                "status": "LINK_ONLY_NOT_LICENSED_FOR_INGESTION",
                "url": "https://www.aramon.com/formigal-panticosa/partes/parteNieve?prevision=0",
            },
            "pistes": {"status": "NOT_AVAILABLE_NOT_LICENSED"},
            "lifts": {"status": "NOT_AVAILABLE_NOT_LICENSED"},
            "webcams": {
                "status": "LINK_ONLY",
                "url": "https://www.aramon.com/formigal-panticosa",
            },
            "weather_current": weather_current,
            "snowmaking_current": snowmaking_current,
            "weather_history_24h": station.get("observations") or [],
            "snowfall_24h": {"status": "NOT_REPORTED_BY_AEMET_BULLETIN"},
            "snow_depth": snow_depth_by_resort.get(resort, {"status": "NOT_AVAILABLE"}),
            "snow_quality": {"status": "NOT_AVAILABLE"},
            "hourly_forecast": {"status": "NOT_AVAILABLE_COMMERCIAL_SOURCE_NOT_CONFIGURED"},
            "daily_mountain_forecast": {
                "status": "STALE" if (forecast or {}).get("status") == "DEGRADED_LAST_SUCCESS" else (forecast or {}).get("status", "MISSING"),
                "fetched_at": (forecast or {}).get("last_success_at") or (forecast or {}).get("fetched_at"),
                "age_seconds": (forecast or {}).get("age_seconds"),
                "shared_regional_payload": forecast_payload,
                "source_scope": "Pirineo Aragonés; not piste-level",
            },
            "history_7d": history_7d,
        }

    return _no_store({
        "product": "LIVE-ARAMON",
        "status": "PARTIAL_SOURCE_GATED",
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "resorts": resorts,
        "sources": {
            "aemet_mountain_forecast": forecast,
            "aemet_mountain_bulletin": snow,
            "aemet_station_observations": station_weather,
            "aemet_daily_history": daily_history,
            "continuous_store": sources,
        },
        "alerts": {"panel": "SEE_OFFICIAL_AEMET_FEED_ENDPOINT", "email": "NOT_CONFIGURED", "deduplication": "NOT_CONFIGURED"},
        "exports": {"csv": "ENDPOINT_IMPLEMENTED_CI_PENDING", "pdf": "ENDPOINT_IMPLEMENTED_CI_PENDING"},
        "commercial_notice": "Aramón piste/lift/webcam content remains link-only until written commercial reuse permission is established. Open-Meteo Free is excluded.",
    })


@router.get("/api/ops/data-trust")
async def ops_data_trust():
    from .data_trust import build_data_trust
    return _no_store(build_data_trust())


@router.get("/api/ops/data-trust.csv")
async def ops_data_trust_csv():
    from fastapi import Response

    from .data_trust import build_data_trust, to_csv

    payload = build_data_trust()
    generated = (payload.get("evaluated_at") or "sin-fecha").replace(":", "").replace("+", "")
    headers = {
        "Cache-Control": "no-store",
        "Content-Disposition": f'attachment; filename="data-trust-{generated}.csv"',
    }
    return Response(content=to_csv(payload), media_type="text/csv; charset=utf-8", headers=headers)


@router.post("/api/realtime/refresh")
async def realtime_refresh(
    include_satellite: bool = Query(default=False),
    authorization: str | None = Header(default=None),
):
    _require_admin(authorization)
    from .ingestion_scheduler import run_mvp_ingestion_cycle
    from .realtime_situation import build_realtime_situation
    cycle = await run_mvp_ingestion_cycle(include_satellite=include_satellite)
    return _no_store({
        "cycle": {
            "official": cycle.get("official"),
            "continuous": {
                "results": (cycle.get("continuous") or {}).get("results"),
                "finished_at": (cycle.get("continuous") or {}).get("finished_at"),
            },
        },
        "situation": build_realtime_situation(),
    })


@router.get("/api/ops/sector-board")
async def ops_sector_board(resort: str = Query(default="formigal", pattern="^(formigal)$")):
    if os.getenv("PILOT_COMMERCIAL_MODE", "false").strip().lower() in {"1", "true", "yes", "on"}:
        raise HTTPException(
            status_code=403,
            detail="Legacy sector board uses Aramon content and public weather not cleared for commercial pilot use. Use /api/pilot/live-aramon.",
        )
    from .catalog import PISTES
    from .engine import simulate, MODEL_VERSION
    from .snow_observations import fetch_aramon_report, sector_observation
    from .weather import forecast_bundle
    from .scientific_ops import sector_management_board

    mode = os.getenv("DATA_MODE", "public")
    if mode not in ("demo", "open_meteo", "public"):
        mode = "public"
    weather_mode = "demo" if mode == "demo" else mode
    weather_bundle = await forecast_bundle(42.77, -0.36, weather_mode)
    try:
        snow_report = await fetch_aramon_report()
    except Exception:
        snow_report = {"status": "source_unavailable", "observations": {}}
    pistes = [p for p in PISTES if p.resort == resort]
    pairs = []
    for piste in pistes:
        observation = sector_observation(snow_report, piste.resort, piste.sector)
        if observation is None:
            # The legacy engine creates a synthetic snowpack when its initial
            # observation is absent. Never expose that prior through the
            # operator-facing sector board as if it were a current forecast.
            simulation = {
                "initial_swe_status": "missing_fresh_sector_observation",
                "horizons": {},
                "limitations": [
                    "fresh_sector_snow_observation_missing",
                    "synthetic_initial_prior_not_used_for_sector_board",
                    "model_uncalibrated_local",
                ],
            }
        else:
            simulation = simulate(
                piste, weather_bundle["data"],
                members=int(os.getenv("MONTE_CARLO_MEMBERS", "100")),
                initial_snow_observation=observation,
            )
        pairs.append((piste, simulation))
    independent = {
        "status": "ok",
        "aramon_sectors": [
            {"sector_key": key, "resort": value.get("resort"),
             "sector": value.get("sector"), "depth_min_cm": value.get("depth_min_cm"),
             "depth_max_cm": value.get("depth_max_cm"), "observed_at": value.get("observed_at")}
            for key, value in (snow_report.get("observations") or {}).items()
        ],
        "saih_stations": [],
    }
    board = sector_management_board(
        resort=resort, piste_results=pairs, independent_context=independent,
        weather_meta=weather_bundle.get("metadata"),
    )
    board["mode"] = mode
    board["model_version"] = MODEL_VERSION
    board["forecast_provider"] = (weather_bundle.get("metadata") or {}).get("source")
    return _no_store(board)


@router.get("/api/ingestion/continuous-store")
async def continuous_store_status():
    from . import continuous_store
    try:
        sources = continuous_store.snapshot()
    except Exception as exc:
        raise HTTPException(status_code=503, detail="postgres_continuous_store_unavailable") from exc
    return _no_store({
        "scheduler_enabled": os.getenv("INGESTION_SCHEDULER_ENABLED", "false").lower() in {"1", "true", "yes", "on"},
        "backend": "postgresql",
        "source_count": len(sources),
        "sources": sources,
    })


@router.get("/api/weather/metno")
async def metno_weather_forecast(
    resort: str = Query(default="formigal", pattern="^(formigal|panticosa)$"),
):
    """Expose the persisted MET Norway forecast without coercing it into hourly Open-Meteo fields."""
    import math
    from . import continuous_store

    source_id = f"metno_locationforecast_{resort}"
    try:
        stored = continuous_store.get(source_id, allow_last_success=True)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="metno_postgres_store_unavailable") from exc
    if not stored:
        raise HTTPException(status_code=503, detail="metno_forecast_not_acquired")
    payload = stored.get("payload") or stored.get("last_success_payload")
    if not isinstance(payload, dict):
        raise HTTPException(status_code=503, detail="metno_forecast_payload_unavailable")
    properties = payload.get("properties") or {}
    timeseries = properties.get("timeseries")
    if not isinstance(timeseries, list) or not timeseries:
        raise HTTPException(status_code=503, detail="metno_forecast_timeseries_missing")

    def number(value):
        if isinstance(value, bool):
            return None
        try:
            parsed = float(value)
        except (TypeError, ValueError, OverflowError):
            return None
        return parsed if math.isfinite(parsed) else None

    points = []
    for item in timeseries:
        if not isinstance(item, dict) or not isinstance(item.get("time"), str):
            continue
        data = item.get("data") if isinstance(item.get("data"), dict) else {}
        instant = data.get("instant") if isinstance(data.get("instant"), dict) else {}
        details = instant.get("details") if isinstance(instant.get("details"), dict) else {}
        precipitation = None
        precipitation_period_hours = None
        for period_hours in (1, 6, 12):
            period = data.get(f"next_{period_hours}_hours")
            period_details = period.get("details") if isinstance(period, dict) else None
            if isinstance(period_details, dict) and "precipitation_amount" in period_details:
                precipitation = number(period_details.get("precipitation_amount"))
                precipitation_period_hours = period_hours
                break
        points.append({
            "time": item["time"],
            "air_temperature_c": number(details.get("air_temperature")),
            "relative_humidity_pct": number(details.get("relative_humidity")),
            "wind_speed_ms": number(details.get("wind_speed")),
            "wind_from_direction_deg": number(details.get("wind_from_direction")),
            "cloud_area_fraction_pct": number(details.get("cloud_area_fraction")),
            "air_pressure_at_sea_level_hpa": number(details.get("air_pressure_at_sea_level")),
            "dew_point_temperature_c": number(details.get("dew_point_temperature")),
            "precipitation_amount_mm": precipitation,
            "precipitation_period_hours": precipitation_period_hours,
            "symbol_code": next((
                (data.get(f"next_{period}_hours") or {}).get("summary", {}).get("symbol_code")
                for period in (1, 6, 12)
                if isinstance(data.get(f"next_{period}_hours"), dict)
                and isinstance((data.get(f"next_{period}_hours") or {}).get("summary"), dict)
                and (data.get(f"next_{period}_hours") or {}).get("summary", {}).get("symbol_code")
            ), None),
        })

    if not points:
        raise HTTPException(status_code=503, detail="metno_forecast_timeseries_invalid")
    extra = stored.get("extra") or {}
    fetched_at = extra.get("retrieved_at_utc") or stored.get("last_success_at") or stored.get("fetched_at")
    age_seconds = None
    if fetched_at:
        try:
            fetched = datetime.fromisoformat(str(fetched_at).replace("Z", "+00:00"))
            if fetched.tzinfo is None:
                fetched = fetched.replace(tzinfo=timezone.utc)
            age_seconds = max(0.0, (datetime.now(timezone.utc) - fetched).total_seconds())
        except (TypeError, ValueError, OverflowError):
            age_seconds = None
    source_status = stored.get("status")
    last_success_status = stored.get("last_success_status")
    has_last_success = stored.get("last_success_payload") is not None or stored.get("payload") is not None
    if age_seconds is None:
        freshness = "UNKNOWN"
    elif age_seconds > 6 * 60 * 60:
        freshness = "STALE"
    elif source_status in {"ONLINE", "NO_NEW_SCENE"}:
        freshness = "LIVE"
    elif has_last_success:
        freshness = "DEGRADED"
    else:
        freshness = "UNAVAILABLE"

    return _no_store({
        "resort": resort,
        "status": freshness,
        "source_status": source_status,
        "last_success_status": last_success_status,
        "source": "MET Norway Locationforecast 2.0",
        "source_url": stored.get("source_url"),
        "provider_updated_at": extra.get("provider_updated_at") or (properties.get("meta") or {}).get("updated_at"),
        "fetched_at": fetched_at,
        "last_attempt_at": stored.get("fetched_at"),
        "age_seconds": age_seconds,
        "first_valid_at": extra.get("first_valid_at") or points[0]["time"],
        "last_valid_at": extra.get("last_valid_at") or points[-1]["time"],
        "timeseries_count": len(points),
        "model_source": extra.get("model_source", "ECMWF HRES global forecast distributed by MET Norway"),
        "model_grid_resolution_km": extra.get("model_grid_resolution_km", 9),
        "temporal_resolution": extra.get("temporal_resolution", "provider_native_hourly_then_6h"),
        "license": extra.get("license", "CC BY 4.0"),
        "attribution": extra.get("attribution", "Weather data © MET Norway, Locationforecast 2.0, CC BY 4.0"),
        "payload_sha256": extra.get("payload_sha256"),
        "expires": extra.get("expires"),
        "last_modified": extra.get("last_modified"),
        "limits": [
            "Pronóstico global de aproximadamente 9 km; no es una predicción por pista.",
            "La precipitación conserva el intervalo nativo de 1, 6 o 12 horas; no se interpreta como nevada ni espesor de nieve.",
            "No incluye SWE, profundidad del manto, estratigrafía ni peligro de aludes.",
        ],
        "points": points,
    })


@router.get("/api/pilot/live-aramon.csv")
async def live_aramon_pilot_csv():
    """Export the current source-gated two-resort board with provenance."""
    import csv
    import io
    import json
    from fastapi import Response

    response = await live_aramon_pilot_status()
    payload = json.loads(response.body.decode("utf-8"))
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow([
        "resort", "dataset", "status", "value", "unit", "source",
        "source_url", "valid_at", "fetched_at", "age_seconds", "license_status",
    ])
    for resort, data in (payload.get("resorts") or {}).items():
        writer.writerow([resort, "official_part", data.get("official_part", {}).get("status"),
                         "", "", "Aramon", data.get("official_part", {}).get("url"),
                         "", "", "", "NOT_CLEARED_LINK_ONLY"])
        writer.writerow([resort, "pistes", data.get("pistes", {}).get("status"),
                         "", "", "Aramon", data.get("official_part", {}).get("url"),
                         "", "", "", "NOT_CLEARED_LINK_ONLY"])
        writer.writerow([resort, "lifts", data.get("lifts", {}).get("status"),
                         "", "", "Aramon", data.get("official_part", {}).get("url"),
                         "", "", "", "NOT_CLEARED_LINK_ONLY"])
        writer.writerow([resort, "webcams", data.get("webcams", {}).get("status"),
                         "", "", "Aramon", data.get("webcams", {}).get("url"),
                         "", "", "", "LINK_ONLY"])
        weather = data.get("weather_current") or {}
        writer.writerow([resort, "temperature", weather.get("status"),
                         weather.get("temperature_c"), "°C", "AEMET " + str(weather.get("station_id") or ""),
                         weather.get("source_url", ""), weather.get("observed_at", ""),
                         weather.get("fetched_at", ""), weather.get("age_seconds", ""),
                         "COMMERCIAL_REUSE_WITH_ATTRIBUTION" if weather.get("status") == "AVAILABLE" else ""])
        writer.writerow([resort, "wind_speed", weather.get("status"),
                         (weather.get("wind") or {}).get("speed_kmh"), "km/h", "AEMET " + str(weather.get("station_id") or ""),
                         weather.get("source_url", ""), weather.get("observed_at", ""),
                         weather.get("fetched_at", ""), weather.get("age_seconds", ""),
                         "COMMERCIAL_REUSE_WITH_ATTRIBUTION" if weather.get("status") == "AVAILABLE" else ""])
        writer.writerow([resort, "wind_gust", weather.get("status"),
                         (weather.get("gust") or {}).get("speed_kmh"), "km/h", "AEMET " + str(weather.get("station_id") or ""),
                         weather.get("source_url", ""), weather.get("observed_at", ""),
                         weather.get("fetched_at", ""), weather.get("age_seconds", ""),
                         "COMMERCIAL_REUSE_WITH_ATTRIBUTION" if weather.get("status") == "AVAILABLE" else ""])
        writer.writerow([resort, "precipitation", weather.get("status"),
                         weather.get("precipitation_mm"), "mm", "AEMET " + str(weather.get("station_id") or ""),
                         weather.get("source_url", ""), weather.get("observed_at", ""),
                         weather.get("fetched_at", ""), weather.get("age_seconds", ""),
                         "COMMERCIAL_REUSE_WITH_ATTRIBUTION" if weather.get("status") == "AVAILABLE" else ""])
        snow = data.get("snowfall_24h") or {}
        writer.writerow([resort, "snowfall_24h", snow.get("status"),
                         "", "cm", "", "", "", "", "", "NOT_REPORTED_BY_AEMET_BULLETIN"])
        depth = data.get("snow_depth") or {}
        writer.writerow([resort, "snow_depth", depth.get("status"),
                         depth.get("value_cm"), "cm", "AEMET" if depth.get("status") in {"AVAILABLE", "STALE"} else "",
                         depth.get("source_url", ""), depth.get("valid_at", ""),
                         depth.get("fetched_at", ""), depth.get("age_seconds", ""),
                         "COMMERCIAL_REUSE_WITH_ATTRIBUTION" if depth.get("status") == "AVAILABLE" else ""])
        writer.writerow([resort, "snow_quality", data.get("snow_quality", {}).get("status"),
                         "", "", "", "", "", "", "", ""])
        writer.writerow([resort, "hourly_forecast", data.get("hourly_forecast", {}).get("status"),
                         "", "", "", "", "", "", "", ""])
        forecast = data.get("daily_mountain_forecast") or {}
        forecast_payload = forecast.get("shared_regional_payload") or {}
        forecast_days = forecast_payload.get("days") or []
        if forecast_days:
            for day in forecast_days:
                writer.writerow([resort, "daily_mountain_forecast", day.get("status", "AVAILABLE"),
                                 day.get("summary", ""), "", "AEMET", day.get("source_url", ""),
                                 day.get("validity", ""), day.get("fetched_at", ""),
                                 "", "COMMERCIAL_REUSE_WITH_ATTRIBUTION"])
        else:
            writer.writerow([resort, "daily_mountain_forecast", forecast.get("status"),
                             "", "", "AEMET", "", "", "", "", "COMMERCIAL_REUSE_WITH_ATTRIBUTION"])
        history = data.get("history_7d") or {}
        history_rows = history.get("observations") or []
        if history_rows:
            for day in history_rows:
                writer.writerow([
                    resort, "aemet_daily_history", history.get("status"),
                    json.dumps(day, ensure_ascii=False, sort_keys=True), "daily",
                    "AEMET " + str(history.get("station_id") or ""),
                    history.get("source_url", ""), day.get("date", ""),
                    history.get("fetched_at", ""), "", "COMMERCIAL_REUSE_WITH_ATTRIBUTION",
                ])
        else:
            writer.writerow([resort, "aemet_daily_history", history.get("status"),
                             "", "daily", "AEMET", history.get("source_url", ""),
                             "", history.get("fetched_at", ""), "", "COMMERCIAL_REUSE_WITH_ATTRIBUTION"])
    headers = {
        "Cache-Control": "no-store",
        "Content-Disposition": 'attachment; filename="live-aramon-status.csv"',
    }
    return Response(content=output.getvalue(), media_type="text/csv; charset=utf-8", headers=headers)


@router.get("/api/pilot/live-aramon.pdf")
async def live_aramon_pilot_pdf():
    """Generate a compact PDF status report without copying unlicensed Aramon content."""
    import io
    import json
    from xml.sax.saxutils import escape
    from fastapi import Response
    try:
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_CENTER
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import mm
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether
    except ImportError as exc:
        raise HTTPException(status_code=503, detail="pdf_export_dependency_unavailable") from exc

    response = await live_aramon_pilot_status()
    payload = json.loads(response.body.decode("utf-8"))
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, rightMargin=16 * mm, leftMargin=16 * mm,
        topMargin=16 * mm, bottomMargin=16 * mm, title="LIVE-ARAMON status",
        author="NIEVE",
    )
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="PilotTitle", parent=styles["Title"], alignment=TA_CENTER, fontSize=17, leading=21))
    styles.add(ParagraphStyle(name="SmallNote", parent=styles["BodyText"], fontSize=8, leading=10))
    story = [
        Paragraph("LIVE-ARAMON · Formigal y Panticosa", styles["PilotTitle"]),
        Spacer(1, 4 * mm),
        Paragraph("Informe de estado y procedencia · " + escape(str(payload.get("evaluated_at", ""))), styles["Normal"]),
        Paragraph("Estado del producto: " + escape(str(payload.get("status", "UNKNOWN"))), styles["Heading2"]),
        Paragraph("Este informe no es un parte oficial de apertura, un aviso de seguridad ni una predicción validada por pista.", styles["SmallNote"]),
        Spacer(1, 5 * mm),
    ]
    table_rows = [["Estación", "Dato", "Estado", "Valor / detalle", "Fuente"]]
    for resort, data in (payload.get("resorts") or {}).items():
        weather = data.get("weather_current") or {}
        weather_value = (str(weather.get("temperature_c")) + " °C" + (" · DESACTUALIZADO" if weather.get("status") == "STALE" else "") + "; wind " +
                         str((weather.get("wind") or {}).get("speed_kmh")) + " km/h; gust " +
                         str((weather.get("gust") or {}).get("speed_kmh")) + " km/h") if weather.get("status") in {"AVAILABLE", "STALE"} else "Sin dato"
        table_rows.append([
            resort.title(), "Meteorología", str(weather.get("status", "UNKNOWN")),
            weather_value, "AEMET " + str(weather.get("station_id") or ""),
        ])
        snow = data.get("snowfall_24h") or {}
        table_rows.append([
            resort.title(), "Pistas", str(data.get("pistes", {}).get("status", "UNKNOWN")), "—", "Aramón · enlace",
        ])
        table_rows.append([
            resort.title(), "Remontes", str(data.get("lifts", {}).get("status", "UNKNOWN")), "—", "Aramón · enlace",
        ])
        table_rows.append([
            resort.title(), "Nieve nueva 24 h", str(snow.get("status", "UNKNOWN")),
            "No publicada por este boletín", "AEMET",
        ])
        depth = data.get("snow_depth") or {}
        depth_value = (
            str(depth.get("value_cm")) + " cm · lectura " + str(depth.get("valid_at") or "sin fecha")
            + (" · DESACTUALIZADO" if depth.get("status") == "STALE" else "")
        ) if depth.get("status") in {"AVAILABLE", "STALE"} else "Sin dato"
        table_rows.append([
            resort.title(), "Espesor total del manto", str(depth.get("status", "UNKNOWN")), depth_value, "AEMET",
        ])
        table_rows.append([
            resort.title(), "Previsión horaria", str(data.get("hourly_forecast", {}).get("status", "UNKNOWN")), "Sin dato", "—",
        ])
        history = data.get("history_7d") or {}
        for day in history.get("observations") or []:
            daily_detail = (
                str(day.get("date") or "Fecha no disponible")
                + "; Tmax " + str(day.get("tmax_c") if day.get("tmax_c") is not None else "—") + " °C"
                + "; Tmin " + str(day.get("tmin_c") if day.get("tmin_c") is not None else "—") + " °C"
                + "; precipitación " + str(day.get("precipitation_00_24_mm") if day.get("precipitation_00_24_mm") is not None else "—") + " mm"
            )
            table_rows.append([
                resort.title(), "Histórico diario AEMET", str(history.get("status", "UNKNOWN")),
                daily_detail, "AEMET " + str(history.get("station_id") or ""),
            ])
    table = Table(table_rows, colWidths=[22*mm, 27*mm, 42*mm, 46*mm, 37*mm], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#24364b")),
        ("TEXTCOLOR", (0,0), (-1,0), colors.white),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
        ("FONTSIZE", (0,0), (-1,-1), 7),
        ("GRID", (0,0), (-1,-1), 0.35, colors.HexColor("#9aa7b4")),
        ("VALIGN", (0,0), (-1,-1), "TOP"),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#f2f5f8")]),
        ("LEFTPADDING", (0,0), (-1,-1), 4),
        ("RIGHTPADDING", (0,0), (-1,-1), 4),
        ("TOPPADDING", (0,0), (-1,-1), 4),
        ("BOTTOMPADDING", (0,0), (-1,-1), 4),
    ]))
    story.append(table)
    story.append(Spacer(1, 5 * mm))
    forecast = ((payload.get("resorts") or {}).get("formigal") or {}).get("daily_mountain_forecast") or {}
    forecast_payload = forecast.get("shared_regional_payload") or {}
    days = forecast_payload.get("days") or []
    story.append(Paragraph("Predicción regional AEMET · Pirineo Aragonés", styles["Heading2"]))
    if days:
        for day in days:
            story.append(KeepTogether([
                Paragraph(escape(str(day.get("validity") or "Validez no indicada")), styles["Heading3"]),
                Paragraph(escape(str(day.get("summary") or "Sin detalle")), styles["BodyText"]),
                Spacer(1, 2 * mm),
            ]))
    else:
        story.append(Paragraph("No hay boletín diario almacenado en el momento de generación.", styles["BodyText"]))
    story.extend([
        Spacer(1, 4 * mm),
        Paragraph("Parte oficial, estados de pistas/remontes y webcams Aramón: enlace únicamente; no se han reproducido contenidos porque no se ha acreditado permiso de reutilización comercial.", styles["SmallNote"]),
        Paragraph("Fuente meteorológica: AEMET. Reutilización con atribución según su nota legal. La previsión es regional y diaria; no es horaria ni específica por pista. La nieve nueva de estación no equivale al espesor total del manto.", styles["SmallNote"]),
        Paragraph("Sin datos no significa cero, sin nieve, pista cerrada ni riesgo ausente. No se garantiza disponibilidad, precisión ni actualización en tiempo real.", styles["SmallNote"]),
        Paragraph("Exportación generada por NIEVE · apoyo a la decisión, no sistema oficial de apertura o seguridad.", styles["SmallNote"]),
    ])
    doc.build(story)
    headers = {
        "Cache-Control": "no-store",
        "Content-Disposition": 'attachment; filename="live-aramon-status.pdf"',
    }
    return Response(content=buffer.getvalue(), media_type="application/pdf", headers=headers)
