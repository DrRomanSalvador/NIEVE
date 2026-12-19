"""Reproducible, fail-closed historical snow forecast evaluation.

Input CSV is a long table. Synthetic fixtures may test this module but must never
be used as validation evidence. No missing value is coerced to zero.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REQUIRED_COLUMNS = {
    "station_id", "valid_time", "variable", "value", "unit", "source",
    "license", "retrieved_at", "quality_flag", "record_type", "issue_time",
    "season",
}
ALLOWED_VARIABLES = {
    "snow_depth_cm", "snow_density_kg_m3", "swe_mm", "precipitation_mm",
    "temperature_c", "wind_speed_ms", "shortwave_radiation_w_m2",
    "snowline_m", "ros_event", "ros_probability",
}
GOOD_FLAGS = {"good", "passed", "accepted", "verified"}
CANONICAL_UNITS = {"snow_depth_cm": "cm", "snow_density_kg_m3": "kg/m3", "swe_mm": "mm", "precipitation_mm": "mm", "temperature_c": "degC", "wind_speed_ms": "m/s", "shortwave_radiation_w_m2": "W/m2", "snowline_m": "m", "ros_event": "1", "ros_probability": "1"}


def parse_dt(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"timestamp_must_be_timezone_aware:{value}")
    return parsed.astimezone(timezone.utc)


def season_start(season: str) -> int:
    # Accept "2024-2025" or "2024"; reject ambiguous labels.
    first = season.split("-", 1)[0]
    if len(first) != 4 or not first.isdigit():
        raise ValueError(f"invalid_season:{season}")
    return int(first)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_raw_manifest(raw_dir: Path, manifest_path: Path) -> dict[str, Any]:
    if not manifest_path.exists():
        return {"status": "BLOCKED", "verified_files": [], "errors": ["raw_manifest_missing"]}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = manifest.get("entries", [])
    errors: list[str] = []
    verified: list[dict[str, str]] = []
    for index, entry in enumerate(entries):
        required = ("file", "source", "url", "downloaded_at", "license", "commercial_use", "unit", "coverage", "sha256")
        missing = [key for key in required if key not in entry or entry[key] is None or entry[key] == ""]
        if missing:
            errors.append(f"entry_{index}_missing:{','.join(missing)}")
            continue
        if entry["commercial_use"] is not True:
            errors.append(f"entry_{index}_commercial_use_not_cleared")
            continue
        relative = Path(entry["file"])
        if relative.is_absolute() or ".." in relative.parts:
            errors.append(f"entry_{index}_unsafe_path")
            continue
        path = raw_dir / relative
        if not path.is_file():
            errors.append(f"entry_{index}_file_missing:{entry['file']}")
            continue
        actual = sha256_file(path)
        if actual.lower() != entry["sha256"].lower():
            errors.append(f"entry_{index}_sha256_mismatch:{entry['file']}")
            continue
        verified.append({"file": entry["file"], "sha256": actual, "source": entry["source"], "license": entry["license"]})
    if not entries:
        errors.append("no_raw_source_files_registered")
    return {"status": "PASS" if entries and not errors else "BLOCKED", "verified_files": verified, "errors": errors}


def read_normalized(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"normalized_schema_missing:{','.join(sorted(missing))}")
        rows = []
        for line, row in enumerate(reader, start=2):
            if not row.get("value", "").strip():
                row["quality_flag"] = "missing"
            if row.get("variable") not in ALLOWED_VARIABLES:
                raise ValueError(f"unsupported_variable_line_{line}:{row.get('variable')}")
            if row.get("unit") != CANONICAL_UNITS.get(row.get("variable")):
                raise ValueError("noncanonical_unit_line_" + str(line))
            if not row.get("source", "").strip() or not row.get("license", "").strip():
                raise ValueError("missing_provenance_line_" + str(line))
            if row.get("record_type") == "forecast" and not row.get("issue_time", "").strip():
                raise ValueError("forecast_issue_time_missing_line_" + str(line))
            if row.get("record_type") not in {"observation", "forecast"}:
                raise ValueError(f"invalid_record_type_line_{line}")
            season_start(row.get("season", ""))
            if row.get("value", "").strip() and not math.isfinite(float(row["value"])):
                raise ValueError("non_finite_value_line_" + str(line))
            parse_dt(row["valid_time"])
            parse_dt(row["retrieved_at"])
            if row.get("issue_time", "").strip():
                parse_dt(row["issue_time"])
            rows.append(row)
        return rows


def _metrics(pairs: list[tuple[float, float]]) -> dict[str, float | int | None]:
    if not pairs:
        return {"n": 0, "mae": None, "rmse": None, "bias": None}
    errors = [pred - obs for obs, pred in pairs]
    return {
        "n": len(pairs),
        "mae": sum(abs(error) for error in errors) / len(errors),
        "rmse": math.sqrt(sum(error * error for error in errors) / len(errors)),
        "bias": sum(errors) / len(errors),
    }


def _seasonal_climatology(training: list[dict[str, str]], station_id: str, valid_time: datetime) -> float | None:
    candidates = []
    for row in training:
        if row["station_id"] != station_id or row["variable"] != "snow_depth_cm":
            continue
        if row["quality_flag"].lower() not in GOOD_FLAGS or not row["value"].strip():
            continue
        dt = parse_dt(row["valid_time"])
        if (dt.month, dt.day) == (valid_time.month, valid_time.day):
            candidates.append(float(row["value"]))
    return statistics.median(candidates) if candidates else None



def _calibration_summary(pairs: list[tuple[int, float]], bins: int = 10) -> dict[str, Any]:
    if not pairs:
        return {"expected_calibration_error": None, "bins": []}
    grouped = [[] for _ in range(bins)]
    for observed, probability in pairs:
        index = min(bins - 1, int(probability * bins))
        grouped[index].append((observed, probability))
    summary = []
    weighted_error = 0.0
    total = len(pairs)
    for index, values in enumerate(grouped):
        if values:
            mean_probability = sum(p for _, p in values) / len(values)
            observed_frequency = sum(y for y, _ in values) / len(values)
            weighted_error += len(values) / total * abs(mean_probability - observed_frequency)
        else:
            mean_probability = None
            observed_frequency = None
        summary.append({"lower": index / bins, "upper": (index + 1) / bins, "n": len(values), "mean_probability": mean_probability, "observed_frequency": observed_frequency})
    return {"expected_calibration_error": weighted_error, "bins": summary}

def evaluate(rows: list[dict[str, str]], holdout_season: str) -> dict[str, Any]:
    holdout_start = season_start(holdout_season)
    observations = [
        r for r in rows if r["record_type"] == "observation"
        and r["quality_flag"].lower() in GOOD_FLAGS and r["value"].strip()
    ]
    training = [r for r in observations if season_start(r["season"]) < holdout_start]
    test_forecasts = [
        r for r in rows if r["record_type"] == "forecast"
        and r["season"] == holdout_season and r["value"].strip()
        and r["quality_flag"].lower() in GOOD_FLAGS
    ]
    obs_index: dict[tuple[str, str, str], list[dict[str, str]]] = defaultdict(list)
    for row in observations:
        obs_index[(row["station_id"], row["valid_time"], row["variable"])].append(row)

    depth_pairs = {"model": [], "persistence": [], "climatology": []}
    ros_truth: list[int] = []
    ros_pred: list[int] = []
    ros_prob: list[tuple[int, float]] = []
    matched_rows = 0

    for forecast in test_forecasts:
        issue = parse_dt(forecast["issue_time"])
        valid = parse_dt(forecast["valid_time"])
        if issue >= valid:
            continue
        if forecast["variable"] == "snow_depth_cm":
            matches = obs_index.get((forecast["station_id"], forecast["valid_time"], "snow_depth_cm"), [])
            if not matches:
                continue
            observed = float(matches[-1]["value"])
            prior = [
                r for r in observations
                if r["station_id"] == forecast["station_id"]
                and r["variable"] == "snow_depth_cm"
                and parse_dt(r["valid_time"]) < issue
            ]
            if not prior:
                continue
            persistence_row = max(prior, key=lambda r: parse_dt(r["valid_time"]))
            climatology = _seasonal_climatology(training, forecast["station_id"], valid)
            if climatology is None:
                continue
            depth_pairs["model"].append((observed, float(forecast["value"])))
            depth_pairs["persistence"].append((observed, float(persistence_row["value"])))
            depth_pairs["climatology"].append((observed, climatology))
            matched_rows += 1
        elif forecast["variable"] == "ros_probability":
            matches = obs_index.get((forecast["station_id"], forecast["valid_time"], "ros_event"), [])
            if not matches:
                continue
            truth = int(float(matches[-1]["value"]) >= 0.5)
            probability = float(forecast["value"])
            if not 0 <= probability <= 1:
                raise ValueError("ros_probability_out_of_range")
            ros_truth.append(truth)
            ros_pred.append(int(probability >= 0.5))
            ros_prob.append((truth, probability))

    ros_tp = sum(t == 1 and p == 1 for t, p in zip(ros_truth, ros_pred))
    ros_fp = sum(t == 0 and p == 1 for t, p in zip(ros_truth, ros_pred))
    ros_fn = sum(t == 1 and p == 0 for t, p in zip(ros_truth, ros_pred))
    ros_metrics = {
        "n": len(ros_truth),
        "precision": ros_tp / (ros_tp + ros_fp) if ros_tp + ros_fp else None,
        "recall": ros_tp / (ros_tp + ros_fn) if ros_tp + ros_fn else None,
        "false_positives": ros_fp,
        "brier": sum((p - t) ** 2 for t, p in ros_prob) / len(ros_prob) if ros_prob else None,
        "calibration": _calibration_summary(ros_prob),
    }
    model_mae = _metrics(depth_pairs["model"])["mae"]
    persistence_mae = _metrics(depth_pairs["persistence"])["mae"]
    climatology_mae = _metrics(depth_pairs["climatology"])["mae"]
    model_improves_baseline = bool(model_mae is not None and ((persistence_mae is not None and model_mae < persistence_mae) or (climatology_mae is not None and model_mae < climatology_mae)))
    return {
        "holdout_season": holdout_season,
        "training_seasons": sorted({r["season"] for r in training}),
        "training_observation_rows": len(training),
        "holdout_forecast_rows": len(test_forecasts),
        "matched_snow_depth_pairs": matched_rows,
        "snow_depth_cm": {name: _metrics(pairs) for name, pairs in depth_pairs.items()},
        "ros": ros_metrics,
        "model_improves_baseline_mae": model_improves_baseline,
        "status": "EVALUABLE" if matched_rows else "BLOCKED_NO_MATCHED_INDEPENDENT_PAIRS",
        "rules": [
            "forward temporal holdout; no random split",
            "observations only from accepted quality flags",
            "persistence uses latest observation strictly before forecast issue time",
            "climatology uses training seasons only and matching month/day",
            "no missing value is replaced with zero",
            "reanalysis and satellite products are not treated as in-situ snow-depth observations",
        ],
    }


def run(raw_dir: Path, manifest_path: Path, normalized_path: Path, holdout_season: str) -> dict[str, Any]:
    manifest_result = verify_raw_manifest(raw_dir, manifest_path)
    rows = read_normalized(normalized_path)
    admitted_pairs = {(item["source"], item["license"]) for item in manifest_result["verified_files"]}
    unregistered_pairs = sorted({(row["source"], row["license"]) for row in rows} - admitted_pairs)
    if unregistered_pairs:
        manifest_result["errors"].append("normalized_source_or_license_not_in_verified_manifest")
        manifest_result["status"] = "BLOCKED"
    evaluation = evaluate(rows, holdout_season) if rows else {
        "status": "BLOCKED_NO_NORMALIZED_ROWS", "holdout_season": holdout_season,
        "training_observation_rows": 0, "holdout_forecast_rows": 0,
        "matched_snow_depth_pairs": 0,
        "snow_depth_cm": {name: _metrics([]) for name in ("model", "persistence", "climatology")},
        "ros": {"n": 0, "precision": None, "recall": None, "false_positives": None, "brier": None},
    }
    ready = manifest_result["status"] == "PASS" and evaluation["status"] == "EVALUABLE" and evaluation.get("model_improves_baseline_mae") is True and len(evaluation.get("training_seasons", [])) >= 2
    return {
        "schema_version": "data-to-validation/1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "status": "DATASET_AND_BACKTEST_READY" if ready else "BLOCKED",
        "raw_manifest": manifest_result,
        "normalized_rows": len(rows),
        "evaluation": evaluation,
        "decision": "GO" if ready else "NO-GO",
        "reason": None if ready else "NO-GO: requires checksummed commercially cleared raw sources, at least two prior training seasons, a matched independent holdout, and improvement over persistence or climatology.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=Path(__file__).resolve().parents[2] / "data/raw")
    parser.add_argument("--manifest", type=Path, default=Path(__file__).resolve().parents[2] / "data/raw/manifest.json")
    parser.add_argument("--normalized", type=Path, default=Path(__file__).resolve().parents[2] / "data/normalized/observations.csv")
    parser.add_argument("--holdout-season", required=True, help="e.g. 2025-2026")
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[2] / "data/validation/backtest.json")
    args = parser.parse_args()
    result = run(args.raw_dir, args.manifest, args.normalized, args.holdout_season)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["decision"] == "GO" else 2


if __name__ == "__main__":
    raise SystemExit(main())
