"""Scientific-operational layer for resort management decision support."""
from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any


def _finite(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def ensemble_horizon_diagnostics(horizon_block: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(horizon_block, dict):
        return {"status": "MISSING_HORIZON"}
    median = _finite(horizon_block.get("median_depth_cm"))
    p10 = _finite(horizon_block.get("p10_depth_cm"))
    p90 = _finite(horizon_block.get("p90_depth_cm"))
    continuity = _finite(horizon_block.get("physical_continuity_probability"))
    spread = (p90 - p10) if p10 is not None and p90 is not None else None
    relative_spread = (spread / abs(median)) if spread is not None and median is not None and abs(median) > 1e-6 else None
    return {
        "status": "OK",
        "median_depth_cm": median,
        "p10_depth_cm": p10,
        "p90_depth_cm": p90,
        "spread_p90_p10_cm": spread,
        "relative_spread": relative_spread,
        "physical_continuity_probability": continuity,
        "ensemble_members": horizon_block.get("ensemble_members"),
        "probability_semantics": "empirical_ensemble_frequency_not_calibrated_event_probability",
        "limitations": list(horizon_block.get("limitations") or []) or ["no_local_probability_calibration"],
    }


def prediction_scientific_pack(sim_result: dict[str, Any], *, snow_observation: dict | None,
                               independent_context: dict | None) -> dict[str, Any]:
    horizons = sim_result.get("horizons") if isinstance(sim_result.get("horizons"), dict) else sim_result
    horizon_stats = {}
    for key in ("24h", "48h", "72h", "7d", "14d"):
        if isinstance(horizons, dict) and key in horizons:
            horizon_stats[key] = ensemble_horizon_diagnostics(horizons.get(key))
    residual = {"status": "NO_PISTE_OBSERVATION", "note": "No independent piste-level depth exists."}
    if snow_observation and horizon_stats.get("24h", {}).get("median_depth_cm") is not None:
        dmin = _finite(snow_observation.get("depth_min_cm"))
        dmax = _finite(snow_observation.get("depth_max_cm"))
        if dmin is not None and dmax is not None:
            mid = 0.5 * (dmin + dmax)
            forecast = horizon_stats["24h"]["median_depth_cm"]
            residual = {
                "status": "CONTEXTUAL_SECTOR_ONLY",
                "sector_mid_cm": mid,
                "model_median_24h_cm": forecast,
                "residual_cm": forecast - mid if forecast is not None else None,
                "note": "Residual is model median minus sector mid-range. Not piste verification.",
            }
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "initial_swe_status": sim_result.get("initial_swe_status"),
        "model_class": "experimental_single_layer_ensemble_screening",
        "calibration_status": "UNCALIBRATED_LOCAL",
        "horizon_diagnostics": horizon_stats,
        "contextual_residual": residual,
        "saih_station_context": (independent_context or {}).get("saih_stations") or [],
    }


def _management_flags(cont24: list[float], med24: list[float], sector_obs: dict | None) -> list[str]:
    flags = []
    if cont24 and sum(cont24) / len(cont24) < 0.5:
        flags.append("LOW_MODELED_PHYSICAL_CONTINUITY_24H")
    if med24 and sum(med24) / len(med24) < 30:
        flags.append("LOW_MODELED_MEDIAN_DEPTH_24H")
    if sector_obs is None:
        flags.append("NO_FRESH_SECTOR_ARAMON_ANCHOR")
    else:
        flags.append("SECTOR_ARAMON_ANCHOR_PRESENT")
    if not flags:
        flags.append("NO_AUTOMATIC_RISK_FLAG")
    return flags


def sector_management_board(* , resort: str, piste_results: list, independent_context: dict | None,
                            weather_meta: dict | None) -> dict[str, Any]:
    sectors: dict[str, list] = {}
    for piste, result in piste_results:
        sector = getattr(piste, "sector", None) or "unknown"
        horizons = result.get("horizons") if isinstance(result.get("horizons"), dict) else result
        h24 = ensemble_horizon_diagnostics((horizons or {}).get("24h"))
        h48 = ensemble_horizon_diagnostics((horizons or {}).get("48h"))
        sectors.setdefault(sector, []).append({
            "piste_id": getattr(piste, "id", None),
            "name": getattr(piste, "name", None),
            "difficulty": getattr(piste, "difficulty", None),
            "h24": h24,
            "h48": h48,
            "initial_swe_status": result.get("initial_swe_status"),
        })
    board = []
    for sector, items in sorted(sectors.items()):
        cont24 = [i["h24"].get("physical_continuity_probability") for i in items if i["h24"].get("physical_continuity_probability") is not None]
        med24 = [i["h24"].get("median_depth_cm") for i in items if i["h24"].get("median_depth_cm") is not None]
        sector_obs = None
        if independent_context:
            for obs in independent_context.get("aramon_sectors") or []:
                if obs.get("sector") == sector and obs.get("resort") == resort:
                    sector_obs = obs
                    break
        board.append({
            "sector": sector,
            "piste_count": len(items),
            "mean_continuity_24h": sum(cont24) / len(cont24) if cont24 else None,
            "mean_median_depth_24h_cm": sum(med24) / len(med24) if med24 else None,
            "min_median_depth_24h_cm": min(med24) if med24 else None,
            "aramon_sector_observation": sector_obs,
            "management_flags": _management_flags(cont24, med24, sector_obs),
            "pistes": items,
        })
    return {
        "resort": resort,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "weather_source": (weather_meta or {}).get("source"),
        "weather_synthetic": (weather_meta or {}).get("synthetic"),
        "product_intent": "operator_decision_support_screening",
        "calibration_status": "UNCALIBRATED_LOCAL",
        "sectors": board,
        "independent_observations": {
            "aramon_sectors": (independent_context or {}).get("aramon_sectors") or [],
            "saih_stations": (independent_context or {}).get("saih_stations") or [],
        },
        "disclaimer": (
            "Screening board for technical evaluation. Opening/closing decisions remain "
            "the operator's responsibility and require official procedures and field verification."
        ),
    }
