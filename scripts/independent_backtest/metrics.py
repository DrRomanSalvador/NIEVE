"""Error metrics, baseline skill, grouped aggregation. N is always reported."""
from __future__ import annotations

import math
from collections import defaultdict

import numpy as np

from .joins import Pair

MIN_N_METRICS = 1
MIN_N_UNCERTAINTY = 30
SEASONS = {12: "DJF", 1: "DJF", 2: "DJF", 3: "MAM", 4: "MAM", 5: "MAM", 6: "JJA", 7: "JJA", 8: "JJA",
           9: "SON", 10: "SON", 11: "SON"}


def season(p: Pair) -> str:
    return SEASONS[p.valid_time.month]


def altitude_band(p: Pair) -> str:
    if p.elevation_m is None:
        return "UNKNOWN"
    lo = int(p.elevation_m // 500) * 500
    return f"{lo}-{lo + 499}m"


def basic(pairs: list[Pair], *, seed: int = 20261217, n_boot: int = 1000, min_n_uncertainty: int = MIN_N_UNCERTAINTY) -> dict:
    n = len(pairs)
    if n < MIN_N_METRICS:
        return {"n": 0, "status": "NO_EVALUABLE"}
    err = np.array([p.forecast - p.observed for p in pairs], dtype=float)
    out = {"n": n, "status": "EVALUATED", "mae": float(np.mean(np.abs(err))),
           "rmse": float(math.sqrt(np.mean(err ** 2))), "bias": float(np.mean(err)),
           "n_stations": len({p.station_id for p in pairs})}
    if n >= min_n_uncertainty:
        rng = np.random.default_rng(seed)
        # Bootstrap by station-day cluster is not valid with few stations; resample pairs and say so.
        idx = rng.integers(0, n, size=(n_boot, n))
        sample = err[idx]
        mae = np.mean(np.abs(sample), axis=1)
        out["mae_ci95"] = [float(np.percentile(mae, 2.5)), float(np.percentile(mae, 97.5))]
        out["ci_method"] = "iid pair bootstrap, seed=%d, n_boot=%d (ignores autocorrelation; optimistic)" % (seed, n_boot)
    else:
        out["mae_ci95"] = None
        out["ci_note"] = f"N<{min_n_uncertainty}: uncertainty not reported"
    return out


def skill_vs_baseline(model_pairs: list[Pair], baseline_pairs: list[Pair], min_n: int = MIN_N_UNCERTAINTY) -> dict:
    """MAE and MSE skill on the intersection of identical (station, variable, init, lead) keys."""
    key = lambda p: (p.station_id, p.variable, p.init_time, p.lead_hours)
    base = {key(p): p for p in baseline_pairs}
    common = [(m, base[key(m)]) for m in model_pairs if key(m) in base]
    n = len(common)
    if n < min_n:
        return {"n": n, "status": "NO_EVALUABLE", "reason": f"fewer than {min_n} common model/baseline pairs"}
    # observation must agree, otherwise the baseline is not comparable
    if any(abs(m.observed - b.observed) > 1e-9 for m, b in common):
        return {"n": n, "status": "NO_EVALUABLE", "reason": "observations differ between model and baseline pairs"}
    mm = np.mean([abs(m.forecast - m.observed) for m, _ in common])
    bm = np.mean([abs(b.forecast - b.observed) for _, b in common])
    ms = np.mean([(m.forecast - m.observed) ** 2 for m, _ in common])
    bs = np.mean([(b.forecast - b.observed) ** 2 for _, b in common])
    return {"n": n, "status": "EVALUATED",
            "mae_skill": None if bm == 0 else float(1 - mm / bm),
            "mse_skill": None if bs == 0 else float(1 - ms / bs)}


def aggregate(pairs: list[Pair]) -> dict:
    dims = {"resort": lambda p: p.resort, "station": lambda p: p.station_id, "altitude_band": altitude_band,
            "lead_hours": lambda p: f"{p.lead_hours:g}", "variable": lambda p: p.variable, "season": season}
    out = {}
    for name, fn in dims.items():
        groups = defaultdict(list)
        for p in pairs:
            groups[fn(p)].append(p)
        out[name] = {k: basic(v) for k, v in sorted(groups.items())}
    return out
