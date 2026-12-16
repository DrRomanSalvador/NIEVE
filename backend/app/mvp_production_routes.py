"""MVP production routes: realtime situation, refresh, sector board.

Mounted from main without replacing existing prediction contracts.
"""
from __future__ import annotations

import os
from typing import Any

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

router = APIRouter(tags=["mvp-production"])


def _no_store(payload: dict[str, Any]) -> JSONResponse:
    return JSONResponse(content=payload, headers={"Cache-Control": "no-store"})


@router.get("/api/realtime/situation")
async def realtime_situation():
    from .realtime_situation import build_realtime_situation
    return _no_store(build_realtime_situation())


@router.post("/api/realtime/refresh")
async def realtime_refresh(include_satellite: bool = Query(default=False)):
    from .continuous_ingestion import run_continuous_cycle
    from .realtime_situation import build_realtime_situation
    cycle = await run_continuous_cycle(include_satellite=include_satellite)
    situation = build_realtime_situation()
    return _no_store({
        "cycle": {"results": cycle.get("results"), "finished_at": cycle.get("finished_at")},
        "situation": situation,
    })


@router.get("/api/ops/sector-board")
async def ops_sector_board(resort: str = Query(default="formigal", pattern="^(formigal)$")):
    """Sector board for Formigal. Uses live public weather when possible."""
    from .catalog import PISTES
    from .engine import simulate, MODEL_VERSION
    from .snow_observations import fetch_aramon_report, sector_observation
    from .weather import forecast_bundle
    from .scientific_ops import sector_management_board

    mode = os.getenv("DATA_MODE", "public")
    if mode not in ("demo", "open_meteo", "public"):
        mode = "public"
    # Prefer public/real over synthetic in production MVP surface
    weather_mode = "demo" if mode == "demo" else mode
    weather_bundle = await forecast_bundle(42.77, -0.36, weather_mode)
    try:
        snow_report = await fetch_aramon_report()
    except Exception:
        snow_report = {"status": "source_unavailable", "observations": {}}
    pistes = [p for p in PISTES if p.resort == resort]
    pairs = []
    for p in pistes:
        obs = sector_observation(snow_report, p.resort, p.sector)
        sim = simulate(
            p,
            weather_bundle["data"],
            members=int(os.getenv("MONTE_CARLO_MEMBERS", "100")),
            initial_snow_observation=obs,
        )
        pairs.append((p, sim))
    independent = {
        "status": "ok",
        "aramon_sectors": [
            {
                "sector_key": k,
                "resort": v.get("resort"),
                "sector": v.get("sector"),
                "depth_min_cm": v.get("depth_min_cm"),
                "depth_max_cm": v.get("depth_max_cm"),
                "observed_at": v.get("observed_at"),
            }
            for k, v in (snow_report.get("observations") or {}).items()
        ],
        "saih_stations": [],
    }
    board = sector_management_board(
        resort=resort,
        piste_results=pairs,
        independent_context=independent,
        weather_meta=weather_bundle.get("metadata"),
    )
    board["mode"] = mode
    board["model_version"] = MODEL_VERSION
    board["forecast_provider"] = (weather_bundle.get("metadata") or {}).get("source")
    return _no_store(board)


@router.get("/api/ingestion/continuous-store")
async def continuous_store_status():
    from . import continuous_store
    return _no_store({
        "scheduler_enabled": os.getenv("INGESTION_SCHEDULER_ENABLED", "true").lower() in {"1", "true", "yes", "on"},
        "store": continuous_store.snapshot(),
    })
