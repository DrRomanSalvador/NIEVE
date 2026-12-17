"""Independent backtest runner. Returns NO_EVALUABLE with explicit blockers when no valid pairs exist.

Usage:
  python -m scripts.independent_backtest.runner --out-dir OUT \
     [--stations stations.json] [--observations obs.csv --observations-meta obs.meta.json] \
     [--forecasts fc.jsonl --forecasts-meta fc.meta.json] [--baseline-model-id ID] \
     [--source-audit audit.json]
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from . import SCHEMA_VERSION
from .importers import load_forecast_archive, load_observations, load_stations
from .joins import JoinConfig, join_pairs
from .metrics import MIN_N_UNCERTAINTY, aggregate, basic, skill_vs_baseline
from .schema import canonical_json, is_trusted_source, sha256_bytes
from .splits import leave_one_station_out, rolling_origin

MIN_PAIRS_DATA_READY = 30
MIN_STATIONS_DATA_READY = 3
MIN_TRAIN_PAIRS = 10
MIN_TEST_PAIRS = 10
MIN_TEST_STATIONS = 3

STATE_ORDER = ["IMPLEMENTED", "DATA_READY", "PRECALIBRATION_BACKTESTED", "CALIBRATED",
               "SEALED_OOS_EVALUATED", "VALIDATED_FOR_SCOPE"]


def _state(achieved: bool, reason: str, blocked: bool = False) -> dict:
    return {"achieved": achieved, "status": "ACHIEVED" if achieved else ("BLOCKED" if blocked else "NOT_ACHIEVED"),
            "reason": reason}


def run(*, stations_path=None, observations=None, forecasts=None, baseline_model_id=None,
        join_cfg: JoinConfig = JoinConfig(), source_audit=None, min_pairs: int = MIN_PAIRS_DATA_READY,
        generated_at: str | None = None) -> dict:
    """observations / forecasts: (path, meta_dict) tuples or None."""
    if isinstance(min_pairs, bool) or not isinstance(min_pairs, int) or min_pairs < 1:
        raise ValueError("min_pairs must be a positive integer")
    blockers: list[dict] = []
    inputs: dict = {}
    stations, st_rej = ([], [])
    if stations_path:
        stations, st_rej = load_stations(stations_path)
        inputs["stations"] = {"path": str(stations_path), "sha256": sha256_bytes(Path(stations_path).read_bytes()),
                              "n": len(stations), "rejections": st_rej}
    else:
        blockers.append({"code": "NO_STATION_REGISTRY"})
    obs_res = fc_res = None
    if observations:
        obs_res = load_observations(observations[0], observations[1])
        inputs["observations"] = {"path": str(observations[0]), "sha256": obs_res.file_sha256, "n_valid": len(obs_res.records),
                                  "n_rejected": len(obs_res.rejections), "provenance_problems": obs_res.provenance_problems,
                                  "rejections_sample": obs_res.rejections[:20], "source_id": observations[1].get("source_id"),
                                  "license": observations[1].get("license"), "source_url": observations[1].get("source_url")}
        blockers += [{"code": c, "input": "observations"} for c in obs_res.provenance_problems]
    else:
        blockers.append({"code": "NO_OBSERVATIONS_PROVIDED"})
    if forecasts:
        fc_res = load_forecast_archive(forecasts[0], forecasts[1])
        inputs["forecasts"] = {"path": str(forecasts[0]), "sha256": fc_res.file_sha256, "n_valid": len(fc_res.records),
                               "n_rejected": len(fc_res.rejections), "provenance_problems": fc_res.provenance_problems,
                               "rejections_sample": fc_res.rejections[:20], "source_id": forecasts[1].get("source_id"),
                               "license": forecasts[1].get("license"), "source_url": forecasts[1].get("source_url")}
        blockers += [{"code": c, "input": "forecasts"} for c in fc_res.provenance_problems]
    else:
        blockers.append({"code": "NO_FORECAST_ARCHIVE_PROVIDED"})

    obs_source_trusted = bool(obs_res and is_trusted_source(observations[1], "in_situ_observation"))
    fc_source_trusted = bool(fc_res and is_trusted_source(forecasts[1], "nwp_forecast"))
    source_trust_ok = obs_source_trusted and fc_source_trusted
    prov_ok = bool(obs_res and fc_res and not obs_res.provenance_problems and
                   not fc_res.provenance_problems and source_trust_ok)
    if obs_res and not obs_source_trusted:
        blockers.append({"code": "SOURCE_NOT_IN_TRUSTED_REGISTRY", "input": "observations",
                         "source_id": observations[1].get("source_id")})
    if fc_res and not fc_source_trusted:
        blockers.append({"code": "SOURCE_NOT_IN_TRUSTED_REGISTRY", "input": "forecasts",
                         "source_id": forecasts[1].get("source_id")})

    pairs, exclusions = [], []
    if obs_res and fc_res and stations and obs_res.records and fc_res.records:
        pairs, exclusions = join_pairs(fc_res.records, obs_res.records, stations, join_cfg)
    if not pairs:
        blockers.append({"code": "NO_COMPATIBLE_FORECAST_OBSERVATION_PAIRS"})

    excl_counts: dict[str, int] = {}
    for e in exclusions:
        excl_counts[e["code"]] = excl_counts.get(e["code"], 0) + 1

    pair_count_ready = len(pairs) >= min_pairs
    n_stations = len({p.station_id for p in pairs})
    station_count_ready = n_stations >= MIN_STATIONS_DATA_READY
    evaluable = pair_count_ready and station_count_ready
    if pairs and not pair_count_ready:
        blockers.append({"code": "PAIRS_BELOW_MINIMUM", "n_pairs": len(pairs), "min_pairs": min_pairs})
    if pair_count_ready and not station_count_ready:
        blockers.append({"code": "INSUFFICIENT_STATION_DIVERSITY", "n_stations": n_stations,
                         "min_stations": MIN_STATIONS_DATA_READY})
    result: dict = {"status": "NO_EVALUABLE", "n_pairs": len(pairs)}
    if evaluable:
        models = sorted({p.model_id for p in pairs})
        per_model = {}
        for m in models:
            mp = [p for p in pairs if p.model_id == m]
            temporal_folds = rolling_origin(mp, min_train_pairs=MIN_TRAIN_PAIRS,
                                             min_test_pairs=MIN_TEST_PAIRS,
                                             min_test_stations=MIN_TEST_STATIONS)
            entry = {"overall": basic(mp), "aggregates": aggregate(mp),
                     "rolling_origin": [{"fold": f["fold"], "n_train": len(f["train"]), "metrics_test": basic(f["test"])}
                                        for f in temporal_folds],
                     "n_rolling_origin_folds": len(temporal_folds),
                     "leave_one_station_out": [{"held_out": f["held_out_station"], "metrics_test": basic(f["test"])}
                                               for f in leave_one_station_out(mp)]}
            if baseline_model_id and m != baseline_model_id:
                bp = [p for p in pairs if p.model_id == baseline_model_id]
                entry["skill_vs_baseline"] = skill_vs_baseline(mp, bp)
            elif baseline_model_id:
                entry["skill_vs_baseline"] = {"status": "NOT_APPLICABLE", "reason": "model is the baseline"}
            else:
                entry["skill_vs_baseline"] = {"status": "NO_EVALUABLE", "reason": "no baseline_model_id declared"}
            per_model[m] = entry
        temporal_ready = bool(per_model) and all(e["n_rolling_origin_folds"] > 0 for e in per_model.values())
        if temporal_ready and prov_ok:
            result = {"status": "EVALUATED_PRECALIBRATION", "n_pairs": len(pairs), "per_model": per_model}
        elif temporal_ready:
            blockers.append({"code": "UNTRUSTED_OR_UNVERIFIED_SOURCE"})
            result = {"status": "UNVERIFIED_INPUTS_DESCRIPTIVE_ONLY", "n_pairs": len(pairs), "per_model": per_model}
        else:
            blockers.append({"code": "NO_ROLLING_ORIGIN_FOLDS"})
            result = {"status": "DESCRIPTIVE_ONLY_NO_TEMPORAL_HOLDOUT", "n_pairs": len(pairs), "per_model": per_model}

    states = {
        "IMPLEMENTED": _state(True, "pipeline code and tests present in scripts/independent_backtest"),
        "DATA_READY": _state(evaluable and prov_ok,
                             f"{len(pairs)} compatible pairs (min {min_pairs}) across {n_stations} stations (min {MIN_STATIONS_DATA_READY}); provenance ok={prov_ok}",
                             blocked=not (evaluable and prov_ok)),
        "PRECALIBRATION_BACKTESTED": _state(
            result["status"] == "EVALUATED_PRECALIBRATION" and prov_ok,
            "metrics evaluated on a valid rolling-origin temporal holdout"
            if result["status"] == "EVALUATED_PRECALIBRATION" and prov_ok
            else ("no valid rolling-origin temporal holdout" if evaluable and prov_ok else "insufficient paired data or provenance"),
            blocked=True),
        "CALIBRATED": _state(False, "no calibration fit performed by this pipeline; requires frozen train split and separate approval", blocked=True),
        "SEALED_OOS_EVALUATED": _state(False, "requires a sealed hold-out frozen before calibration; none exists", blocked=True),
        "VALIDATED_FOR_SCOPE": _state(False, "requires SEALED_OOS_EVALUATED and a declared scope; blocked", blocked=True),
    }
    if not states["PRECALIBRATION_BACKTESTED"]["achieved"]:
        states["PRECALIBRATION_BACKTESTED"]["status"] = "BLOCKED"

    report = {
        "schema_version": SCHEMA_VERSION,
        "generated_at_utc": generated_at or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "result": result,
        "states": states,
        "empirical_claims": {"precalibration_metrics": result["status"] == "EVALUATED_PRECALIBRATION" and prov_ok,
                             "calibrated": False, "sealed_oos": False, "validated_for_scope": False},
        "blockers": blockers,
        "inputs": inputs,
        "join_config": vars(join_cfg) if hasattr(join_cfg, "__dict__") else {},
        "join_exclusion_counts": excl_counts,
        "min_pairs": min_pairs,
        "min_stations_data_ready": MIN_STATIONS_DATA_READY,
        "min_train_pairs_per_fold": MIN_TRAIN_PAIRS,
        "min_test_pairs_per_fold": MIN_TEST_PAIRS,
        "min_test_stations_per_fold": MIN_TEST_STATIONS,
        "min_n_uncertainty": MIN_N_UNCERTAINTY,
        "source_audit": source_audit,
        "notice": "Reanalysis (CERRA/ERA5), fixtures, synthetic data, annual aggregates and inventory metadata are never used as observations or forecasts.",
    }
    body = {k: v for k, v in report.items() if k != "generated_at_utc"}
    report["report_sha256"] = sha256_bytes(canonical_json(body))
    return report


def to_markdown(report: dict) -> str:
    L = ["# Independent backtest report", "", f"Generated (UTC): {report['generated_at_utc']}",
         f"Result: **{report['result']['status']}** (N pairs = {report['result']['n_pairs']})", "",
         "## States", "", "| State | Status | Reason |", "|---|---|---|"]
    for k in STATE_ORDER:
        s = report["states"][k]
        L.append(f"| {k} | {s['status']} | {s['reason']} |")
    L += ["", "## Blockers", ""]
    L += [f"- `{b['code']}`" + (f" ({b['input']})" if b.get("input") else "") for b in report["blockers"]] or ["- none"]
    L += ["", "## Inputs", ""]
    for name, i in report["inputs"].items():
        L.append(f"- {name}: sha256 `{i.get('sha256')}`, valid={i.get('n_valid', i.get('n'))}")
    if report["join_exclusion_counts"]:
        L += ["", "## Join exclusions", ""] + [f"- {k}: {v}" for k, v in sorted(report["join_exclusion_counts"].items())]
    for m, e in report["result"].get("per_model", {}).items():
        o = e["overall"]
        L += ["", f"## Model {m}", "", f"N={o['n']} MAE={o['mae']:.3f} RMSE={o['rmse']:.3f} bias={o['bias']:.3f} (stations={o['n_stations']})",
              f"Skill vs baseline: {json.dumps(e['skill_vs_baseline'])}"]
    L += ["", f"Report SHA-256: `{report['report_sha256']}`", "", report["notice"], ""]
    return "\n".join(L)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--stations")
    ap.add_argument("--observations"); ap.add_argument("--observations-meta")
    ap.add_argument("--forecasts"); ap.add_argument("--forecasts-meta")
    ap.add_argument("--baseline-model-id")
    ap.add_argument("--source-audit")
    ap.add_argument("--max-distance-m", type=float, default=1000.0)
    ap.add_argument("--max-elevation-diff-m", type=float, default=150.0)
    ap.add_argument("--min-pairs", type=int, default=MIN_PAIRS_DATA_READY)
    a = ap.parse_args(argv)
    load = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))
    obs = (a.observations, load(a.observations_meta)) if a.observations and a.observations_meta else None
    fc = (a.forecasts, load(a.forecasts_meta)) if a.forecasts and a.forecasts_meta else None
    audit = load(a.source_audit) if a.source_audit else None
    rep = run(stations_path=a.stations, observations=obs, forecasts=fc, baseline_model_id=a.baseline_model_id,
              join_cfg=JoinConfig(a.max_distance_m, a.max_elevation_diff_m), source_audit=audit, min_pairs=a.min_pairs)
    out = Path(a.out_dir); out.mkdir(parents=True, exist_ok=True)
    (out / "independent_backtest_report.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
    (out / "independent_backtest_report.md").write_text(to_markdown(rep), encoding="utf-8")
    print(f"result={rep['result']['status']} n_pairs={rep['result']['n_pairs']} report_sha256={rep['report_sha256']}")
    return 0  # NO_EVALUABLE is a valid, verifiable outcome, not a process failure


if __name__ == "__main__":
    raise SystemExit(main())
