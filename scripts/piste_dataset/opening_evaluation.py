"""Independent evaluation of per-piste opening probabilities.

Only sealed out-of-sample predictions with explicit operator labels are accepted.
This module scores probabilities; it does not train a model or create labels.
"""
from __future__ import annotations

import math
import random
from datetime import datetime
from collections import defaultdict
from typing import Any


class EvaluationError(ValueError):
    pass


def _logit(p: float) -> float:
    p = min(1.0 - 1e-12, max(1e-12, p))
    return math.log(p / (1.0 - p))


def _auc(rows: list[tuple[float, int]]) -> float | None:
    positives = sum(y for _, y in rows)
    negatives = len(rows) - positives
    if not positives or not negatives:
        return None
    ordered = sorted(rows, key=lambda x: x[0])
    rank_sum = 0.0
    i = 0
    while i < len(ordered):
        j = i + 1
        while j < len(ordered) and ordered[j][0] == ordered[i][0]:
            j += 1
        avg_rank = ((i + 1) + j) / 2.0
        rank_sum += avg_rank * sum(y for _, y in ordered[i:j])
        i = j
    return (rank_sum - positives * (positives + 1) / 2.0) / (positives * negatives)


def _average_precision(rows: list[tuple[float, int]]) -> float | None:
    positives = sum(y for _, y in rows)
    if not positives:
        return None
    ordered = sorted(rows, key=lambda x: x[0], reverse=True)
    tp = fp = 0
    area = 0.0
    previous_recall = 0.0
    i = 0
    while i < len(ordered):
        j = i + 1
        while j < len(ordered) and ordered[j][0] == ordered[i][0]:
            j += 1
        tp += sum(y for _, y in ordered[i:j])
        fp += (j - i) - sum(y for _, y in ordered[i:j])
        recall = tp / positives
        precision = tp / (tp + fp)
        area += (recall - previous_recall) * precision
        previous_recall = recall
        i = j
    return area


def _calibration_fit(rows: list[tuple[float, int]]) -> dict[str, float | str | None]:
    """Fit y ~ logistic(intercept + slope*logit(p)) by Newton-Raphson."""
    if len({y for _, y in rows}) < 2:
        return {"status": "NOT_ESTIMABLE_SINGLE_CLASS", "intercept": None, "slope": None}
    xs = [_logit(p) for p, _ in rows]
    ys = [y for _, y in rows]
    a, b = 0.0, 1.0
    for _ in range(100):
        g0 = g1 = h00 = h01 = h11 = 0.0
        for x, y in zip(xs, ys):
            z = max(-35.0, min(35.0, a + b * x))
            q = 1.0 / (1.0 + math.exp(-z))
            w = max(1e-12, q * (1.0 - q))
            e = y - q
            g0 += e
            g1 += e * x
            h00 += w
            h01 += w * x
            h11 += w * x * x
        det = h00 * h11 - h01 * h01
        if det <= 1e-14:
            return {"status": "NOT_ESTIMABLE_SINGULAR", "intercept": None, "slope": None}
        da = (h11 * g0 - h01 * g1) / det
        db = (h00 * g1 - h01 * g0) / det
        a += da
        b += db
        if max(abs(da), abs(db)) < 1e-8:
            return {"status": "ESTIMATED", "intercept": a, "slope": b}
    return {"status": "NOT_CONVERGED", "intercept": None, "slope": None}


def _scores(rows: list[tuple[float, int]], bins: int) -> dict[str, Any]:
    n = len(rows)
    brier = sum((p - y) ** 2 for p, y in rows) / n
    eps = 1e-15
    log_loss = -sum(y * math.log(max(eps, p)) + (1-y) * math.log(max(eps, 1-p))
                    for p, y in rows) / n
    prevalence = sum(y for _, y in rows) / n
    groups: dict[int, list[tuple[float, int]]] = defaultdict(list)
    for p, y in rows:
        groups[min(bins - 1, int(p * bins))].append((p, y))
    reliability = []
    ece = 0.0
    for idx in range(bins):
        g = groups.get(idx, [])
        if not g:
            continue
        mean_p = sum(p for p, _ in g) / len(g)
        observed = sum(y for _, y in g) / len(g)
        ece += len(g) / n * abs(mean_p - observed)
        reliability.append({"bin_lower": idx / bins, "bin_upper": (idx + 1) / bins,
                            "n": len(g), "mean_probability": mean_p,
                            "observed_frequency": observed})
    return {
        "n": n, "n_open": sum(y for _, y in rows), "n_closed": n - sum(y for _, y in rows),
        "prevalence_open": prevalence, "brier_score": brier, "log_loss": log_loss,
        "roc_auc": _auc(rows), "pr_auc_average_precision": _average_precision(rows),
        "expected_calibration_error": ece, "reliability_bins": reliability,
        "calibration_intercept_slope": _calibration_fit(rows),
        "brier_reference_prevalence": prevalence * (1.0 - prevalence),
    }


def evaluate_opening_probabilities(records: list[dict], *, sealed_oos: bool,
                                   expected_horizon_hours: int,
                                   min_n: int = 30, bins: int = 10,
                                   bootstrap_replicates: int = 1000,
                                   seed: int = 20261217) -> dict:
    """Score only explicitly sealed OOS predictions with operator OPEN/CLOSED labels.

    Cluster bootstrap resamples piste IDs, retaining all observations within each
    sampled piste. Its interval assumes independent piste clusters.
    """
    if not sealed_oos:
        return {"status": "BLOCKED", "reason": "SEALED_OOS_NOT_ATTESTED", "n": 0}
    if expected_horizon_hours <= 0 or min_n < 1 or bins < 2 or bootstrap_replicates < 0:
        raise EvaluationError("INVALID_EVALUATION_CONFIGURATION")
    valid = []
    rejected = []
    seen = set()
    for i, row in enumerate(records):
        try:
            piste = str(row["piste_id"]).strip()
            resort = str(row["resort"]).strip()
            issue = str(row["issue_time"])
            target = str(row["target_time"])
            issue_dt = datetime.fromisoformat(issue.replace("Z", "+00:00"))
            target_dt = datetime.fromisoformat(target.replace("Z", "+00:00"))
            if issue_dt.tzinfo is None or target_dt.tzinfo is None:
                raise EvaluationError("TIMEZONE_REQUIRED")
            if target_dt <= issue_dt:
                raise EvaluationError("TARGET_MUST_FOLLOW_ISSUE")
            horizon = float(row["horizon_hours"])
            p = float(row["probability_open"])
            label = str(row["label"]).upper()
            if not piste or not resort:
                raise EvaluationError("IDENTITY_OR_TIME_MISSING")
            actual_horizon = (target_dt - issue_dt).total_seconds() / 3600.0
            if (not math.isfinite(horizon) or horizon != expected_horizon_hours
                    or actual_horizon != expected_horizon_hours):
                raise EvaluationError("HORIZON_OUTSIDE_SCOPE")
            if not math.isfinite(p) or not 0.0 <= p <= 1.0:
                raise EvaluationError("PROBABILITY_INVALID")
            if label not in {"OPEN", "CLOSED"}:
                raise EvaluationError("LABEL_NOT_BINARY_OPERATOR_STATE")
            key = (piste, issue, target)
            if key in seen:
                raise EvaluationError("DUPLICATE_PREDICTION_KEY")
            seen.add(key)
            valid.append({"piste_id": piste, "resort": resort, "issue_time": issue,
                          "target_time": target, "p": p, "y": int(label == "OPEN")})
        except (KeyError, TypeError, ValueError) as exc:
            rejected.append({"index": i, "code": str(exc) or type(exc).__name__})
    rows = [(r["p"], r["y"]) for r in valid]
    base = {"n": len(rows), "n_rejected": len(rejected), "rejections": rejected,
            "horizon_hours": expected_horizon_hours, "n_pistes": len({r["piste_id"] for r in valid}),
            "n_resorts": len({r["resort"] for r in valid})}
    if len(rows) < min_n:
        return {"status": "NO_EVALUABLE", "reason": "BELOW_MINIMUM_SAMPLE_SIZE",
                **base, "minimum_n": min_n}
    if len({y for _, y in rows}) < 2:
        return {"status": "NO_EVALUABLE", "reason": "SINGLE_CLASS_HOLDOUT",
                **base, "minimum_n": min_n}
    result = _scores(rows, bins)
    clusters: dict[str, list[tuple[float, int]]] = defaultdict(list)
    for r in valid:
        clusters[r["piste_id"]].append((r["p"], r["y"]))
    ids = sorted(clusters)
    ci = None
    if bootstrap_replicates and len(ids) >= 10:
        rng = random.Random(seed)
        samples = []
        for _ in range(bootstrap_replicates):
            chosen = [ids[rng.randrange(len(ids))] for _ in ids]
            boot = [item for piste_id in chosen for item in clusters[piste_id]]
            samples.append(sum((p-y)**2 for p, y in boot) / len(boot))
        samples.sort()
        lo = samples[max(0, int(0.025 * len(samples)) - 1)]
        hi = samples[min(len(samples)-1, int(0.975 * len(samples)))]
        ci = {"metric": "brier_score", "level": 0.95, "lower": lo, "upper": hi,
              "method": "piste_cluster_percentile_bootstrap", "replicates": bootstrap_replicates,
              "independence_assumption": "piste clusters are independent"}
    return {"status": "SCORED_SEALED_OOS", **base, "metrics": result,
            "brier_score_cluster_bootstrap_ci": ci,
            "notice": "Scoring does not itself establish model validity; compare with preregistered baselines and acceptance criteria."}
