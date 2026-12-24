"""Continuous public-source ingestion writing to continuous_store."""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
from email.utils import parsedate_to_datetime

import httpx
from datetime import datetime, timedelta, timezone
from typing import Any

from . import continuous_store

logger = logging.getLogger("nivo.continuous_ingestion")
RESORTS = {"formigal": (42.77, -0.36), "panticosa": (42.7044444, -0.2752778)}
MAX_ATTEMPTS = int(os.getenv("CONTINUOUS_INGEST_MAX_ATTEMPTS", "3"))
RETRY_DELAY_SECONDS = float(os.getenv("CONTINUOUS_INGEST_RETRY_DELAY_SECONDS", "2"))


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


async def _retry(name: str, factory):
    last_exc = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            return await factory()
        except Exception as exc:
            last_exc = exc
            logger.warning("continuous_ingest_retry source=%s attempt=%s error=%s", name, attempt, type(exc).__name__)
            if attempt < MAX_ATTEMPTS:
                await asyncio.sleep(RETRY_DELAY_SECONDS * attempt)
    raise last_exc  # type: ignore[misc]


async def ingest_weather(resort: str = "formigal") -> dict[str, Any]:
    """Legacy Open-Meteo adapter is unavailable in every commercial pilot build.

    Commercial weather ingestion is provided by independently licensed adapters.
    This guard executes before importing the legacy Open-Meteo client.
    """
    pilot_commercial = os.getenv("PILOT_COMMERCIAL_MODE", "false").strip().lower() in {"1", "true", "yes", "on"}
    if pilot_commercial:
        continuous_store.put(
            f"weather_{resort}", None, status="DISABLED",
            extra={
                "reason": "OPEN_METEO_EXCLUDED_FROM_COMMERCIAL_BUILD",
                "provider": "open_meteo",
                "free_api_disabled": True,
                "paid_api_disabled": True,
            },
        )
        return {"status": "DISABLED", "reason": "OPEN_METEO_EXCLUDED_FROM_COMMERCIAL_BUILD"}
    from .weather import forecast_bundle
    lat, lon = RESORTS[resort]
    key = os.getenv("OPEN_METEO_API_KEY", "").strip()
    base = os.getenv("OPEN_METEO_BASE_URL", "https://customer-api.open-meteo.com/v1/forecast").strip()
    mode = "open_meteo" if key and base.startswith("https://customer-api.open-meteo.com/") else "public"
    try:
        async def _run():
            return await forecast_bundle(lat, lon, mode)
        bundle = await _retry("weather", _run)
        meta = bundle.get("metadata") or {}
        if meta.get("synthetic") or meta.get("source") not in {"open_meteo", "open_meteo_public"}:
            raise RuntimeError("non_live_weather")
        stored_bundle = {key: value for key, value in bundle.items() if key != "raw_payload_bytes"}
        continuous_store.put(f"weather_{resort}", {"metadata": meta, "hour_count": len(bundle.get("data") or [])}, status="ONLINE", source_url=str(meta.get("source")), extra={"mode": mode, "snapshot_id": meta.get("snapshot_id")})
        continuous_store.put(f"weather_{resort}_full", stored_bundle, status="ONLINE", source_url=str(meta.get("source")), extra={"mode": mode})
        return {"status": "ONLINE", "mode": mode, "hours": len(bundle.get("data") or [])}
    except Exception as exc:
        continuous_store.put(f"weather_{resort}", None, status="UNAVAILABLE", extra={"error": type(exc).__name__})
        return {"status": "UNAVAILABLE", "error": type(exc).__name__}


async def ingest_metno_forecast(resort: str = "formigal") -> dict[str, Any]:
    """Persist MET Norway's provider-native global forecast with cache compliance."""
    coordinates = RESORTS.get(resort)
    if coordinates is None:
        return {"status": "UNAVAILABLE", "reason": "UNKNOWN_RESORT"}
    latitude, longitude = coordinates
    params = {"lat": f"{latitude:.4f}", "lon": f"{longitude:.4f}"}
    base_url = "https://api.met.no/weatherapi/locationforecast/2.0/complete"
    source_id = f"metno_locationforecast_{resort}"
    source_url = f"{base_url}?lat={params['lat']}&lon={params['lon']}"
    previous_extra: dict[str, Any] = {}
    user_agent = os.getenv(
        "METNO_USER_AGENT",
        "NIEVE/1.0 (+https://github.com/aramonnieve/NIEVE)",
    ).strip()
    try:
        previous = continuous_store.get(source_id, allow_last_success=True)
        previous_extra = (previous or {}).get("extra") or {}
        previous_payload = (previous or {}).get("payload") or (previous or {}).get("last_success_payload")
        expires_raw = previous_extra.get("expires")
        if expires_raw:
            try:
                expires_at = parsedate_to_datetime(expires_raw)
            except (TypeError, ValueError, OverflowError):
                expires_at = None
            if expires_at is not None and datetime.now(timezone.utc) < expires_at:
                return {
                    "status": "NO_NEW_SCENE",
                    "resort": resort,
                    "cached": True,
                    "valid_time_utc": previous_extra.get("first_valid_at"),
                    "expires": expires_raw,
                }
        headers = {"User-Agent": user_agent}
        if previous_extra.get("last_modified"):
            headers["If-Modified-Since"] = previous_extra["last_modified"]
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(20.0, connect=5.0),
            headers=headers,
        ) as client:
            response = await client.get(base_url, params=params)
            if response.status_code == 304 and previous_payload is not None:
                payload = previous_payload
            else:
                response.raise_for_status()
                payload = response.json()
        timeseries = payload.get("properties", {}).get("timeseries")
        if not isinstance(timeseries, list) or not timeseries:
            raise ValueError("metno_locationforecast_timeseries_missing")
        first_valid_at = timeseries[0].get("time")
        last_valid_at = timeseries[-1].get("time")
        meta = payload.get("properties", {}).get("meta", {})
        payload_sha256 = hashlib.sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        ).hexdigest()
        expires = response.headers.get("Expires") or expires_raw
        last_modified = response.headers.get("Last-Modified") or previous_extra.get("last_modified")
        extra = {
            "resort": resort,
            "timeseries_count": len(timeseries),
            "first_valid_at": first_valid_at,
            "last_valid_at": last_valid_at,
            "provider_updated_at": meta.get("updated_at"),
            "retrieved_at_utc": _now(),
            "payload_sha256": payload_sha256,
            "temporal_resolution": "provider_native_hourly_then_6h",
            "model_source": "ECMWF HRES global forecast distributed by MET Norway",
            "model_grid_resolution_km": 9,
            "forecast_horizon": "0-10 days",
            "coordinates_rounded_to_decimals": 4,
            "altitude_adjustment": "provider_global_topography; no local DEM supplied",
            "license": "CC BY 4.0",
            "attribution": "Weather data © MET Norway, Locationforecast 2.0, CC BY 4.0",
            "expires": expires,
            "last_modified": last_modified,
        }
        continuous_store.put(
            source_id,
            payload,
            status="ONLINE",
            source_url=source_url,
            extra=extra,
        )
        return {
            "status": "ONLINE",
            "resort": resort,
            "timesteps": len(timeseries),
            "first_valid_at": first_valid_at,
            "last_valid_at": last_valid_at,
            "payload_sha256": payload_sha256,
        }
    except Exception as exc:
        continuous_store.put(
            source_id,
            None,
            status="UNAVAILABLE",
            source_url=source_url,
            extra={**previous_extra, "resort": resort, "error": type(exc).__name__},
        )
        logger.warning(
            "metno_locationforecast_failed resort=%s error=%s",
            resort,
            type(exc).__name__,
        )
        return {"status": "UNAVAILABLE", "resort": resort, "error": type(exc).__name__}


async def ingest_aramon() -> dict[str, Any]:
    if os.getenv("PILOT_COMMERCIAL_MODE", "false").strip().lower() in {"1", "true", "yes", "on"}:
        continuous_store.put(
            "aramon_snow_report", None, status="DISABLED",
            source_url="https://www.aramon.com/formigal-panticosa/partes/parteNieve?prevision=0",
            extra={"reason": "COMMERCIAL_REUSE_RIGHTS_NOT_ESTABLISHED", "mode": "LINK_ONLY"},
        )
        return {"status": "DISABLED", "reason": "COMMERCIAL_REUSE_RIGHTS_NOT_ESTABLISHED"}
    from .snow_observations import fetch_aramon_report
    try:
        report = await _retry("aramon", lambda: fetch_aramon_report(force_refresh=True))
        status = "ONLINE" if report.get("status") in {"fresh_sector_depth_observations", "fresh_report_without_usable_sector_depths"} else ("DEGRADED" if report.get("stale") or report.get("status") == "stale" else "UNAVAILABLE")
        continuous_store.put("aramon_snow_report", report, status=status, source_url=report.get("source_url"), extra={"observation_count": len(report.get("observations") or {})})
        return {"status": status, "observations": len(report.get("observations") or {})}
    except Exception as exc:
        continuous_store.put("aramon_snow_report", None, status="UNAVAILABLE", extra={"error": type(exc).__name__})
        return {"status": "UNAVAILABLE", "error": type(exc).__name__}


async def ingest_saih() -> dict[str, Any]:
    if os.getenv("PILOT_COMMERCIAL_MODE", "false").strip().lower() in {"1", "true", "yes", "on"}:
        continuous_store.put("saih_telenivometers", None, status="DISABLED",
                             source_url="https://saihebro.es/datos/",
                             extra={"reason": "PRODUCT_LEVEL_COMMERCIAL_TERMS_NOT_VERIFIED"})
        return {"status": "DISABLED", "reason": "PRODUCT_LEVEL_COMMERCIAL_TERMS_NOT_VERIFIED"}
    from .saih_telenivometers import fetch_saih_telenivometers
    try:
        payload = await _retry("saih", lambda: fetch_saih_telenivometers(force_refresh=True))
        stations = payload.get("stations") or []
        available = sum(1 for st in stations if st.get("status") == "AVAILABLE")
        status = "ONLINE" if available else ("DEGRADED" if stations else "UNAVAILABLE")
        continuous_store.put("saih_telenivometers", payload, status=status, source_url="https://www.saihebro.com/", extra={"station_count": len(stations), "available": available})
        return {"status": status, "stations": len(stations), "available": available}
    except Exception as exc:
        continuous_store.put("saih_telenivometers", None, status="UNAVAILABLE", extra={"error": type(exc).__name__})
        return {"status": "UNAVAILABLE", "error": type(exc).__name__}


async def ingest_aemet_mountain() -> dict[str, Any]:
    from .aemet_mountain import fetch_aemet_mountain_bulletin
    try:
        payload = await _retry("aemet", lambda: fetch_aemet_mountain_bulletin(force_refresh=True))
        provider_status = payload.get("status")
        if payload.get("http_status") == 200 and provider_status == "AVAILABLE":
            status = "ONLINE"
        elif provider_status == "STALE":
            status = "STALE"
        elif provider_status == "NO_USABLE_STATION_OBSERVATIONS":
            status = "DEGRADED"
        else:
            status = "UNAVAILABLE"
        stored = {k: v for k, v in payload.items() if k not in {"raw_text", "raw_html"}}
        continuous_store.put(
            "aemet_mountain_bulletin", stored if status != "UNAVAILABLE" else None,
            status=status, source_url=payload.get("source_url"),
            extra={
                "observation_age_seconds": payload.get("observation_age_seconds"),
                "freshness_limit_seconds": payload.get("freshness_limit_seconds"),
            },
        )
        return {"status": status, "observations": len(payload.get("observations") or [])}
    except Exception as exc:
        continuous_store.put("aemet_mountain_bulletin", None, status="UNAVAILABLE", extra={"error": type(exc).__name__})
        return {"status": "UNAVAILABLE", "error": type(exc).__name__}


async def ingest_aemet_station_observations() -> dict[str, Any]:
    """Ingest public hourly AEMET observations for both named mountain stations."""
    try:
        from .aemet_station_observations import fetch_aemet_station_observations
        payload = await _retry("aemet_station_observations", fetch_aemet_station_observations)
        status = payload.get("status")
        if status not in {"ONLINE", "DEGRADED"}:
            status = "UNAVAILABLE"
        continuous_store.put(
            "aemet_station_observations",
            payload if status in {"ONLINE", "DEGRADED"} else None,
            status=status,
            source_url="https://www.aemet.es/es/eltiempo/observacion/ultimosdatos?l=9445L",
            extra={
                "station_ids": ["9445L", "9451F"],
                "station_status": {
                    key: value.get("status") for key, value in (payload.get("stations") or {}).items()
                },
                "attribution": payload.get("attribution"),
                "license_reference": payload.get("license_reference"),
            },
        )
        return {"status": status, "stations": len(payload.get("stations") or {})}
    except Exception as exc:
        continuous_store.put("aemet_station_observations", None, status="UNAVAILABLE", extra={"error": type(exc).__name__})
        return {"status": "UNAVAILABLE", "error": type(exc).__name__}


async def ingest_aemet_daily_history() -> dict[str, Any]:
    """Persist AEMET's rolling seven-day daily summaries for both stations."""
    try:
        from .aemet_daily_history import fetch_aemet_daily_history
        payload = await _retry("aemet_daily_history", fetch_aemet_daily_history)
        status = payload.get("status")
        if status not in {"ONLINE", "DEGRADED"}:
            status = "UNAVAILABLE"
        continuous_store.put(
            "aemet_daily_history",
            payload if status in {"ONLINE", "DEGRADED"} else None,
            status=status,
            source_url="https://www.aemet.es/es/eltiempo/observacion/ultimosdatos?datos=det&k=arn&l=9445L&w=2",
            extra={
                "station_ids": ["9445L", "9451F"],
                "days_requested": 7,
                "attribution": payload.get("attribution"),
                "license_reference": payload.get("license_reference"),
            },
        )
        return {
            "status": status,
            "days_returned": {
                key: value.get("days_returned", 0)
                for key, value in (payload.get("stations") or {}).items()
            },
        }
    except Exception as exc:
        continuous_store.put(
            "aemet_daily_history", None, status="UNAVAILABLE",
            extra={"error": type(exc).__name__},
        )
        return {"status": "UNAVAILABLE", "error": type(exc).__name__}


async def ingest_aemet_mountain_forecast() -> dict[str, Any]:
    """Fetch AEMET's licensed regional daily forecast pages; no hourly/piste inference."""
    try:
        from .aemet_mountain_forecast import fetch_aemet_mountain_forecast
        payload = await _retry("aemet_mountain_forecast", fetch_aemet_mountain_forecast)
        provider_status = payload.get("status")
        status = provider_status if provider_status in {"ONLINE", "DEGRADED"} else "UNAVAILABLE"
        continuous_store.put(
            "aemet_mountain_forecast",
            payload if status in {"ONLINE", "DEGRADED"} else None,
            status=status,
            source_url=payload.get("source_url"),
            extra={
                "days_returned": payload.get("days_returned", 0),
                "pages_requested": payload.get("pages_requested", []),
                "attribution": payload.get("attribution"),
                "license_reference": payload.get("license_reference"),
            },
        )
        return {"status": status, "days_returned": payload.get("days_returned", 0)}
    except Exception as exc:
        continuous_store.put("aemet_mountain_forecast", None, status="UNAVAILABLE", extra={"error": type(exc).__name__})
        return {"status": "UNAVAILABLE", "error": type(exc).__name__}


async def ingest_ecmwf() -> dict[str, Any]:
    """Expose the scheduler's PostgreSQL result without issuing a second ECMWF download.

    The official ingestion scheduler owns acquisition, GRIB validation and NWP
    persistence. This continuous-store entry is only a database-backed status
    projection consumed by source-evidence responses.
    """
    if os.getenv("ECMWF_OPEN_DATA_ENABLED", "true").strip().lower() not in {"1", "true", "yes", "on"}:
        continuous_store.put(
            "ecmwf_open_data", None, status="DISABLED",
            source_url="https://registry.opendata.aws/ecmwf-forecasts/",
            extra={"reason": "ECMWF_OPEN_DATA_DISABLED"},
        )
        return {"status": "DISABLED", "persisted": False}

    try:
        from .db import nwp_persistence_status

        persistence = await nwp_persistence_status()
        runs = int(persistence.get("runs_count") or 0)
        values = int(persistence.get("values_count") or 0)
        latest_run = persistence.get("latest_run_issued_at")
        status = "UNAVAILABLE"
        age_seconds = None
        if latest_run:
            issued = datetime.fromisoformat(str(latest_run).replace("Z", "+00:00"))
            if issued.tzinfo is None:
                issued = issued.replace(tzinfo=timezone.utc)
            now = datetime.now(timezone.utc)
            issued = issued.astimezone(timezone.utc)
            if issued <= now + timedelta(minutes=5):
                age_seconds = max(0, int((now - issued).total_seconds()))
        if persistence.get("status") in {"ready", "schema_ready_no_data"} and runs > 0 and values > 0:
            if age_seconds is not None:
                status = "ONLINE" if age_seconds <= 36 * 60 * 60 else "DEGRADED"

        payload = {
            "status": persistence.get("status"),
            "runs_count": runs,
            "values_count": values,
            "latest_run_issued_at": latest_run,
            "latest_valid_at": persistence.get("latest_valid_at"),
            "age_seconds": age_seconds,
            "acquisition_owner": "ingestion_scheduler.ingest_ecmwf",
            "duplicate_provider_fetch": False,
        }
        continuous_store.put(
            "ecmwf_open_data", payload, status=status,
            source_url="https://registry.opendata.aws/ecmwf-forecasts/",
            extra={"database_backed": True, "provider_requests_from_continuous_cycle": False},
        )
        return {
            "status": status,
            "persisted": runs > 0 and values > 0,
            "runs": runs,
            "values": values,
            "latest_run_issued_at": latest_run,
            "age_seconds": age_seconds,
        }
    except Exception as exc:
        continuous_store.put(
            "ecmwf_open_data", None, status="UNAVAILABLE",
            source_url="https://registry.opendata.aws/ecmwf-forecasts/",
            extra={"error": type(exc).__name__, "provider_requests_from_continuous_cycle": False},
        )
        return {"status": "UNAVAILABLE", "persisted": False, "error": type(exc).__name__}


async def ingest_che_erhin() -> dict[str, Any]:
    if os.getenv("PILOT_COMMERCIAL_MODE", "false").strip().lower() in {"1", "true", "yes", "on"}:
        continuous_store.put("che_erhin_weekly", None, status="DISABLED",
                             source_url="https://www.miteco.gob.es/es/agua/temas/evaluacion-de-los-recursos-hidricos/erhin/",
                             extra={"reason": "PRODUCT_LEVEL_COMMERCIAL_TERMS_NOT_VERIFIED"})
        return {"status": "DISABLED", "reason": "PRODUCT_LEVEL_COMMERCIAL_TERMS_NOT_VERIFIED"}
    try:
        from .che_erhin_weekly import che_erhin_weekly_summary
        payload = await _retry("che", lambda: asyncio.to_thread(che_erhin_weekly_summary) if not asyncio.iscoroutinefunction(che_erhin_weekly_summary) else che_erhin_weekly_summary())
        if asyncio.iscoroutine(payload):
            payload = await payload
        status = "ONLINE" if payload else "DEGRADED"
        continuous_store.put("che_erhin_weekly", payload, status=status, source_url="https://www.chebro.es/")
        return {"status": status}
    except Exception as exc:
        continuous_store.put("che_erhin_weekly", None, status="UNAVAILABLE", extra={"error": type(exc).__name__})
        return {"status": "UNAVAILABLE", "error": type(exc).__name__}


async def ingest_icearagon() -> dict[str, Any]:
    if os.getenv("PILOT_COMMERCIAL_MODE", "false").strip().lower() in {"1", "true", "yes", "on"}:
        continuous_store.put("icearagon_services", None, status="DISABLED",
                             source_url="https://idearagon.aragon.es/",
                             extra={"reason": "COMMERCIAL_REUSE_TERMS_NOT_VERIFIED"})
        return {"status": "DISABLED", "reason": "COMMERCIAL_REUSE_TERMS_NOT_VERIFIED"}
    try:
        from .icearagon_services import fetch_icearagon_official_services
        payload = await _retry("icearagon", lambda: fetch_icearagon_official_services())
        status = "ONLINE" if payload else "DEGRADED"
        continuous_store.put("icearagon_services", payload, status=status, source_url="https://idearagon.aragon.es/")
        return {"status": status}
    except Exception as exc:
        continuous_store.put("icearagon_services", None, status="UNAVAILABLE", extra={"error": type(exc).__name__})
        return {"status": "UNAVAILABLE", "error": type(exc).__name__}


async def ingest_aragon_avalanche_bulletin() -> dict[str, Any]:
    """Acquire and durably retain the official regional Aragón avalanche bulletin.

    This is regional expert danger information, not a piste-level prediction.
    The parser preserves CAAML elevation/aspect references without guessing bands.
    """
    from .aragon_avalanche import fetch_aragon_avalanche_bulletin

    try:
        payload = await _retry(
            "aragon_avalanche",
            lambda: fetch_aragon_avalanche_bulletin(force_refresh=True),
        )
        source_url = payload.get("source_url")
        source_status = payload.get("status")
        if source_status == "AVAILABLE" and payload.get("bulletins"):
            status = "ONLINE"
        elif source_status == "DISABLED":
            status = "DISABLED"
        elif source_status == "UNAVAILABLE":
            status = "UNAVAILABLE"
        else:
            status = "DEGRADED"
        continuous_store.put(
            "aragon_avalanche_bulletin",
            payload if status in {"ONLINE", "DEGRADED"} else None,
            status=status,
            source_url=source_url,
            extra={
                "format": payload.get("format", "CAAML_XML"),
                "scope": payload.get("scope", "REGIONAL_ARAGON_AVALANCHE_BULLETIN"),
                "fetched_at": payload.get("fetched_at"),
                "payload_sha256": payload.get("payload_sha256"),
                "bulletin_count": len(payload.get("bulletins") or []),
                "commercial_reuse_status": payload.get("commercial_reuse_status"),
                "error_code": payload.get("error_code"),
                "limitations": payload.get("limitations") or [],
            },
        )
        return {
            "status": status,
            "bulletin_count": len(payload.get("bulletins") or []),
            "payload_sha256": payload.get("payload_sha256"),
            "scope": "REGIONAL_ONLY",
        }
    except Exception as exc:
        continuous_store.put(
            "aragon_avalanche_bulletin",
            None,
            status="UNAVAILABLE",
            extra={"error": type(exc).__name__},
        )
        return {"status": "UNAVAILABLE", "error": type(exc).__name__}


async def ingest_noaa_teleconnection_indices() -> dict[str, Any]:
    """Persist NOAA daily AO/NAO/PNA at most once per 24 h; never treat them as SSW labels."""
    source_key = "noaa_cpc_daily_teleconnections"
    source_url = "https://ftp.cpc.ncep.noaa.gov/cwlinks/"
    interval_seconds = 24 * 60 * 60
    request_lock_seconds = 15 * 60
    try:
        current = continuous_store.get(source_key, allow_last_success=True) or {}
        last_success_at = current.get("last_success_at")
        if last_success_at:
            parsed_success = datetime.fromisoformat(str(last_success_at).replace("Z", "+00:00"))
            if parsed_success.tzinfo is None:
                raise ValueError("noaa_teleconnections_last_success_timezone_missing")
            age_seconds = max(0.0, (datetime.now(timezone.utc) - parsed_success.astimezone(timezone.utc)).total_seconds())
            if age_seconds < interval_seconds:
                return {
                    "status": "SKIPPED_RECENT_SUCCESS",
                    "last_success_at": last_success_at,
                    "next_request_interval_seconds": max(0, int(interval_seconds - age_seconds)),
                }
        claimed = continuous_store.claim_request(
            source_key,
            interval_seconds=request_lock_seconds,
            source_url=source_url,
            extra={"request_lock_seconds": request_lock_seconds,
                   "successful_refresh_interval_seconds": interval_seconds},
        )
        if not claimed:
            return {
                "status": "SKIPPED_REQUEST_LOCK",
                "last_success_at": last_success_at,
                "retry_after_seconds": request_lock_seconds,
            }
    except Exception as exc:
        logger.warning("noaa_teleconnections_cooldown_unavailable error=%s", type(exc).__name__)
        return {"status": "PERSISTENCE_UNAVAILABLE", "error": type(exc).__name__}
    try:
        from .noaa_teleconnection_indices import fetch_noaa_teleconnection_indices
        payload = await _retry("noaa_teleconnections", fetch_noaa_teleconnection_indices)
        age_days = payload.get("age_days")
        status = "ONLINE" if isinstance(age_days, int) and age_days <= 4 else "DEGRADED"
        continuous_store.put(
            source_key,
            payload,
            status=status,
            source_url=source_url,
            extra={
                "request_lock_seconds": request_lock_seconds,\n                "successful_refresh_interval_seconds": interval_seconds,
                "indices": sorted((payload.get("indices") or {}).keys()),
                "latest_common_date": payload.get("latest_common_date"),
                "age_days": age_days,
                "scientific_scope": payload.get("scientific_scope"),
                "licence_status": payload.get("licence_status"),
                "limitations": payload.get("limitations") or [],
            },
        )
        return {
            "status": status,
            "indices": sorted((payload.get("indices") or {}).keys()),
            "latest_common_date": payload.get("latest_common_date"),
            "age_days": age_days,
        }
    except Exception as exc:
        continuous_store.put(
            source_key, None,
            status="UNAVAILABLE", source_url=source_url,
            extra={"error": type(exc).__name__},
        )
        return {"status": "UNAVAILABLE", "error": type(exc).__name__}


async def run_continuous_cycle(
    *, include_satellite: bool = True, include_weather: bool = True
) -> dict[str, Any]:
    """Run continuous source adapters; the official scheduler owns persisted weather ingestion."""
    started = _now()
    coros = []
    names = []
    if include_weather:
        coros.extend([ingest_weather("formigal"), ingest_weather("panticosa")])
        names.extend(["weather_formigal", "weather_panticosa"])
    coros.extend([
        ingest_aramon(),
        ingest_saih(),
        ingest_aemet_mountain(),
        ingest_aemet_station_observations(),
        ingest_aemet_mountain_forecast(),
        ingest_aemet_daily_history(),
        ingest_ecmwf(),
        ingest_aragon_avalanche_bulletin(),
        ingest_noaa_teleconnection_indices(),
        ingest_che_erhin(),
        ingest_icearagon(),
    ])
    names.extend([
        "aramon", "saih", "aemet_mountain", "aemet_station_observations",
        "aemet_mountain_forecast", "aemet_daily_history", "ecmwf", "aragon_avalanche", "noaa_teleconnections", "che_erhin",
        "icearagon",
    ])
    results = await asyncio.gather(*coros, return_exceptions=True)
    labelled = []
    for name, result in zip(names, results):
        if isinstance(result, Exception):
            labelled.append({"source": name, "status": "ERROR", "error": type(result).__name__})
        else:
            labelled.append({"source": name, **result})
    online = sum(1 for item in labelled if item.get("status") in {"ONLINE", "NO_NEW_SCENE", "DEGRADED"})
    return {
        "started_at": started,
        "finished_at": _now(),
        "results": labelled,
        "online_or_degraded_count": online,
        "continuous_store": continuous_store.snapshot(),
    }
