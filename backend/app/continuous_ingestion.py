"""Continuous public-source ingestion writing to continuous_store."""
from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime, timezone
from typing import Any

from . import continuous_store

logger = logging.getLogger("nivo.continuous_ingestion")
RESORTS = {"formigal": (42.77, -0.36)}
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
        continuous_store.put(f"weather_{resort}", {"metadata": meta, "hour_count": len(bundle.get("data") or [])}, status="ONLINE", source_url=str(meta.get("source")), extra={"mode": mode, "snapshot_id": meta.get("snapshot_id")})
        continuous_store.put(f"weather_{resort}_full", bundle, status="ONLINE", source_url=str(meta.get("source")), extra={"mode": mode})
        return {"status": "ONLINE", "mode": mode, "hours": len(bundle.get("data") or [])}
    except Exception as exc:
        continuous_store.put(f"weather_{resort}", None, status="UNAVAILABLE", extra={"error": type(exc).__name__})
        return {"status": "UNAVAILABLE", "error": type(exc).__name__}


async def ingest_aramon() -> dict[str, Any]:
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
        status = "ONLINE" if payload.get("http_status") == 200 else "DEGRADED"
        continuous_store.put("aemet_mountain_bulletin", {k: v for k, v in payload.items() if k not in {"raw_text", "raw_html"}}, status=status, source_url=payload.get("source_url"))
        return {"status": status}
    except Exception as exc:
        continuous_store.put("aemet_mountain_bulletin", None, status="UNAVAILABLE", extra={"error": type(exc).__name__})
        return {"status": "UNAVAILABLE", "error": type(exc).__name__}


async def run_continuous_cycle(*, include_satellite: bool = True) -> dict[str, Any]:
    started = _now()
    tasks = [ingest_weather("formigal"), ingest_aramon(), ingest_saih(), ingest_aemet_mountain()]
    names = ["weather", "aramon", "saih", "aemet_mountain"]
    results = await asyncio.gather(*tasks, return_exceptions=True)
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
