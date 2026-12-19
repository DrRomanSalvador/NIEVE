#!/usr/bin/env python3
"""Seasonal, leakage-aware NIEVE backtest. Requires authorised independent observations.

Input CSV columns:
observed_at,season,station_id,quality_flag,independent,observed_depth_cm,
model_depth_cm,ros_observed,model_ros_probability

ROS labels may be blank; ROS metrics are then reported as NOT_EVALUABLE.
Depth metrics require finite observed/modelled depth pairs. No interpolation or
zero filling is performed. The last chronological season is held out.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from statistics import mean
from typing import Any

REQUIRED = {
    "observed_at", "season", "station_id", "quality_flag", "independent",
    "observed_depth_cm", "model_depth_cm", "ros_observed", "model_ros_probability",
}


def fail(message: str) -> "NoReturn":
    print(message, file=sys.stderr)
    raise SystemExit(2)


def parse_float(value: str | None) -> float | None:
    if value is None or value.strip() == "":
        return None
    try:
        result = float(value)
    except ValueError:
        return None
    return result if math.isfinite(result) else None


def parse_bool(value: str | None) -> bool | None:
    if value is None or value.strip() == "":
        return None
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "si", "sí"}:
        return True
    if normalized in {"0", "false", "no"}:
        return False
    return None


def load_rows(path: Path) -> list[dict[str, Any]]:
    if not path.exists() or not path.is_file() or path.stat().st_size == 0:
        fail("dataset no disponible")
    try:
        with path.open(newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames or not REQUIRED.issubset(set(reader.fieldnames)):
                fail("dataset no disponible: esquema incompleto")
            rows = list(reader)
    except (OSError, UnicodeError, csv.Error):
        fail("dataset no disponible: no se pudo leer")
    eligible = []
    for row in rows:
        independent = parse_bool(row.get("independent"))
        observed = parse_float(row.get("observed_depth_cm"))
        predicted = parse_float(row.get("model_depth_cm"))
        try:
            timestamp = datetime.fromisoformat((row.get("observed_at") or "").replace("Z", "+00:00"))
        except ValueError:
            continue
        if timestamp.tzinfo is None:
            continue
        if independent is not True or (row.get("quality_flag") or "").strip().lower() not in {"accepted", "valid", "validated"}:
            continue
        if not row.get("season") or not row.get("station_id") or observed is None or predicted is None:
            continue
        if observed < 0 or predicted < 0:
            continue
        row["_timestamp"] = timestamp
        row["_observed"] = observed
        row["_model"] = predicted
        row["_ros_observed"] = parse_bool(row.get("ros_observed"))
        row["_ros_probability"] = parse_float(row.get("model_ros_probability"))
        eligible.append(row)
    if not eligible:
        fail("dataset no disponible: cero observaciones independientes elegibles")
    return sorted(eligible, key=lambda x: x["_timestamp"])


def depth_metrics(pairs: list[tuple[float, float]]) -> dict[str, float | int | None]:
    if not pairs:
        return {"n": 0, "mae_cm": None, "rmse_cm": None, "bias_cm": None}
    errors = [prediction - observed for observed, prediction in pairs]
    return {
        "n": len(errors),
        "mae_cm": round(mean(abs(x) for x in errors), 4),
        "rmse_cm": round(math.sqrt(mean(x * x for x in errors)), 4),
        "bias_cm": round(mean(errors), 4),
    }


def classification_metrics(labels: list[bool], predictions: list[bool]) -> dict[str, float | int | None]:
    if not labels:
        return {"n": 0, "precision": None, "recall": None, "tp": 0, "fp": 0, "fn": 0}
    tp = sum(y and p for y, p in zip(labels, predictions))
    fp = sum((not y) and p for y, p in zip(labels, predictions))
    fn = sum(y and (not p) for y, p in zip(labels, predictions))
    return {
        "n": len(labels),
        "precision": round(tp / (tp + fp), 4) if tp + fp else None,
        "recall": round(tp / (tp + fn), 4) if tp + fn else None,
        "tp": tp, "fp": fp, "fn": fn,
    }


def run_backtest(rows: list[dict[str, Any]], ros_threshold: float = 0.5) -> dict[str, Any]:
    seasons = sorted({row["season"] for row in rows}, key=lambda s: min(
        r["_timestamp"] for r in rows if r["season"] == s
    ))
    if len(seasons) < 5:
        fail("dataset no disponible: se requieren al menos cinco temporadas para split temporal")
    test_season = seasons[-1]
    train = [r for r in rows if r["season"] != test_season]
    test = [r for r in rows if r["season"] == test_season]
    if not train or not test:
        fail("dataset no disponible: split temporal vacío")

    climatology: dict[str, float] = {}
    prevalence: dict[str, float] = {}
    for station in {r["station_id"] for r in train}:
        station_rows = [r for r in train if r["station_id"] == station]
        climatology[station] = mean(r["_observed"] for r in station_rows)
        ros_values = [r["_ros_observed"] for r in station_rows if r["_ros_observed"] is not None]
        if ros_values:
            prevalence[station] = mean(1.0 if x else 0.0 for x in ros_values)

    # Sequential persistence: only the last observation strictly before the
    # prediction timestamp is available. The current target is added afterwards.
    history: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in train:
        history[row["station_id"]].append(row)

    pairs = {"model": [], "persistence": [], "climatology": []}
    ros = {"model": ([], []), "persistence": ([], []), "climatology": ([], [])}
    for row in test:
        station = row["station_id"]
        observed, predicted = row["_observed"], row["_model"]
        pairs["model"].append((observed, predicted))
        prior = history[station]
        prior_depth = prior[-1]["_observed"] if prior else None
        if prior_depth is not None:
            pairs["persistence"].append((observed, prior_depth))
        if station in climatology:
            pairs["climatology"].append((observed, climatology[station]))

        label, probability = row["_ros_observed"], row["_ros_probability"]
        if label is not None:
            if probability is not None and 0 <= probability <= 1:
                ros["model"][0].append(label)
                ros["model"][1].append(probability >= ros_threshold)
            if prior and prior[-1]["_ros_observed"] is not None:
                ros["persistence"][0].append(label)
                ros["persistence"][1].append(prior[-1]["_ros_observed"])
            if station in prevalence:
                ros["climatology"][0].append(label)
                ros["climatology"][1].append(prevalence[station] >= ros_threshold)
        history[station].append(row)

    return {
        "method": "seasonal_holdout_last_season_no_random_split",
        "train_seasons": seasons[:-1],
        "test_season": test_season,
        "train_rows": len(train),
        "test_rows": len(test),
        "independent_rows_total": len(rows),
        "depth_cm": {name: depth_metrics(value) for name, value in pairs.items()},
        "ros": {name: classification_metrics(*value) for name, value in ros.items()},
        "limitations": [
            "The script does not prove source independence; the data owner must attest it.",
            "Only accepted/valid/validated rows marked independent=true are eligible.",
            "Persistence uses the last available prior observation per station.",
            "Climatology uses training-season mean depth and training-season ROS prevalence.",
            "No interpolation, zero filling, random split or use of reanalysis as ground truth.",
            "A single held-out season is a minimal temporal test, not a multi-year validation.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", required=True, help="Authorised independent CSV")
    parser.add_argument("--output", default="backtest-results.json")
    parser.add_argument("--ros-threshold", type=float, default=0.5)
    args = parser.parse_args()
    if not 0 <= args.ros_threshold <= 1:
        fail("ROS threshold must be between 0 and 1")
    rows = load_rows(Path(args.dataset))
    result = run_backtest(rows, args.ros_threshold)
    Path(args.output).write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
