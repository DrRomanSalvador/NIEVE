"""Auditable realtime status backed by PostgreSQL snapshots."""
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any

from . import continuous_store


def _classify(entry: dict[str, Any] | None) -> str:
    if not entry:
        return "MISSING"
    status = entry.get("status") or "UNKNOWN"
    if status in {"ONLINE", "NO_NEW_SCENE"}:
        return "LIVE"
    if status == "STALE":
        return "STALE"
    if status in {"DEGRADED", "DEGRADED_LAST_SUCCESS"}:
        return "DEGRADED"
    if status in {"DISABLED", "UNCONFIGURED"}:
        return "DISABLED"
    return "DOWN"


def build_realtime_situation() -> dict[str, Any]:
    store = continuous_store.snapshot()
    scheduler_on = os.getenv("INGESTION_SCHEDULER_ENABLED", "false").lower() in {"1", "true", "yes", "on"}
    core_keys = [
        "weather_formigal", "weather_formigal_full", "aramon_snow_report",
        "saih_telenivometers", "aemet_mountain_bulletin", "aemet_station_observations", "aemet_mountain_forecast", "ecmwf_open_data",
        "clms_fsc_catalogue", "che_erhin_weekly", "icearagon_services",
    ]
    sources = {}
    counts = {"live": 0, "degraded": 0, "stale": 0, "down": 0, "missing": 0, "disabled": 0}
    for key in core_keys:
        entry = store.get(key)
        category = _classify(entry)
        counts[category.lower()] += 1
        sources[key] = {
            "class": category, "status": (entry or {}).get("status"),
            "fetched_at": (entry or {}).get("fetched_at"),
            "age_seconds": (entry or {}).get("age_seconds"),
            "has_payload": (entry or {}).get("has_payload"),
            "has_last_success": (entry or {}).get("has_last_success"),
            "last_success_at": (entry or {}).get("last_success_at"),
            "backend": (entry or {}).get("backend", "postgresql"),
        }
    if not scheduler_on:
        overall = "SCHEDULER_OFF"
    elif counts["down"] + counts["missing"] + counts["disabled"] == 0 and counts["degraded"] == 0 and counts["stale"] == 0 and counts["live"] > 0:
        overall = "ALL_LIVE"
    elif counts["live"] + counts["degraded"] + counts["stale"] > 0:
        overall = "PARTIAL"
    else:
        overall = "FEED_COLD"
    return {
        "situation_at": datetime.now(timezone.utc).isoformat(),
        "overall": overall,
        "scheduler_enabled": scheduler_on,
        "continuous_store_backend": "postgresql",
        "counts": {**counts, "tracked": len(core_keys)},
        "sources": sources,
        "client_contract": {
            "poll_seconds_recommended": 30,
            "cache": "no-store",
            "meaning": "LIVE means a successful provider fetch within its source freshness contract; STALE means the observation exceeded its declared freshness window; DEGRADED means partial coverage or last-known-good data after a provider fault.",
        },
    }
