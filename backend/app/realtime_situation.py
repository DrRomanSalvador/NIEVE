"""Exact real-time situation surface for any client.

Any browser or machine that opens the product should see the same audited
picture: continuous feed ages, last-known-good, scheduler state, weather mode,
and core source health. No silent failures.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any

from . import continuous_store


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _classify(entry: dict[str, Any] | None) -> str:
    if not entry:
        return "MISSING"
    status = entry.get("status") or "UNKNOWN"
    if status in {"ONLINE", "NO_NEW_SCENE"}:
        return "LIVE"
    if status in {"DEGRADED", "DEGRADED_LAST_SUCCESS"}:
        return "DEGRADED"
    if status in {"DISABLED", "UNCONFIGURED"}:
        return "DISABLED"
    return "DOWN"


def build_realtime_situation() -> dict[str, Any]:
    store = continuous_store.snapshot()
    scheduler_on = os.getenv("INGESTION_SCHEDULER_ENABLED", "true").lower() in {
        "1", "true", "yes", "on"
    }
    core_keys = [
        "weather_formigal",
        "weather_formigal_full",
        "aramon_snow_report",
        "saih_telenivometers",
        "aemet_mountain_bulletin",
        "ecmwf_open_data",
        "clms_fsc_catalogue",
        "che_erhin_weekly",
        "icearagon_services",
    ]
    sources = {}
    live = degraded = down = missing = 0
    for key in core_keys:
        entry = store.get(key)
        klass = _classify(entry)
        if klass == "LIVE":
            live += 1
        elif klass == "DEGRADED":
            degraded += 1
        elif klass == "DOWN":
            down += 1
        elif klass == "MISSING":
            missing += 1
        sources[key] = {
            "class": klass,
            "status": (entry or {}).get("status"),
            "fetched_at": (entry or {}).get("fetched_at"),
            "age_seconds": (entry or {}).get("age_seconds"),
            "has_payload": (entry or {}).get("has_payload"),
            "has_last_success": (entry or {}).get("has_last_success"),
            "last_success_at": (entry or {}).get("last_success_at"),
            "backend": (entry or {}).get("backend"),
        }

    if not scheduler_on:
        overall = "SCHEDULER_OFF"
    elif down + missing == 0 and degraded == 0 and live > 0:
        overall = "ALL_LIVE"
    elif live + degraded > 0 and down + missing == 0:
        overall = "LIVE_WITH_DEGRADED"
    elif live + degraded > 0:
        overall = "PARTIAL"
    else:
        overall = "FEED_COLD"

    return {
        "situation_at": _now(),
        "overall": overall,
        "scheduler_enabled": scheduler_on,
        "continuous_store_backend": "sqlite_file",
        "continuous_store_path": os.getenv(
            "CONTINUOUS_STORE_PATH",
            str(__import__("pathlib").Path(__file__).resolve().parents[2] / "data" / "continuous_feed.sqlite3"),
        ),
        "counts": {
            "live": live,
            "degraded": degraded,
            "down": down,
            "missing": missing,
            "tracked": len(core_keys),
        },
        "sources": sources,
        "client_contract": {
            "poll_seconds_recommended": 30,
            "cache": "no-store",
            "meaning": (
                "This payload is the audited real-time situation of the continuous feed. "
                "DEGRADED means last-known-good is being served after a provider fault."
            ),
        },
    }
