"""Leakage-safe verification metrics for snow and mountain-weather forecasts.
Evaluates paired forecasts and independent observations; never trains or calibrates
the production model. Missing values are counted, never imputed as zero.
"""
from __future__ import annotations
import math
from collections.abc import Iterable, Mapping
from datetime import datetime


def _number(value, field):
    if value is None:
        return None
    if isinstance(value, bool):
        raise ValueError(f"{field} must be numeric, not boolean")
    try:
        value = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{field} must be numeric or null") from exc
    return value if math.isfinite(value) else None


def _rows(rows):
    if isinstance(rows, (str, bytes, Mapping)):
        raise ValueError("rows must be an iterable of mappings")
    result = list(rows)
    if any(not isinstance(row, Mapping) for row in result):
        raise ValueError("every evaluation row must be a mapping")
    return result


def continuous_metrics(rows, *, forecast_key, observation_key, value_range=None):
    errors, missing = [], 0
    for row in _rows(rows):
        forecast = _number(row.get(forecast_key), forecast_key)
        observed = _number(row.get(observation_key), observation_key)
        if forecast is None or observed is None:
            missing += 1
            continue
        if value_range and not (value_range[0] <= forecast <= value_range[1]
                                and value_range[0] <= observed <= value_range[1]):
            raise ValueError("paired values outside declared physical range")
        errors.append(forecast - observed)
    if not errors:
        return {"n": 0, "missing_pairs": missing, "bias": None, "mae": None,
                "rmse": None, "status": "INSUFFICIENT_PAIRED_DATA"}
    n = len(errors)
    return {"n": n, "missing_pairs": missing, "bias": sum(errors) / n,
            "mae": sum(abs(x) for x in errors) / n,
            "rmse": math.sqrt(sum(x*x for x in errors) / n), "status": "SCORED"}


def metrics_by_elevation(rows, *, forecast_key, observation_key, bands_m,
                         elevation_key="elevation_m"):
    bands = []
    for lower, upper in bands_m:
        lo, hi = _number(lower, "band lower"), _number(upper, "band upper")
        if lo is None or hi is None or hi <= lo:
            raise ValueError("elevation bands must have finite increasing bounds")
        bands.append((lo, hi))
    bands.sort()
    if not bands or any(bands[i][1] > bands[i+1][0] for i in range(len(bands)-1)):
        raise ValueError("elevation bands must be non-empty and non-overlapping")
    source, result = _rows(rows), []
    for lower, upper in bands:
        selected, missing_z = [], 0
        for row in source:
            z = _number(row.get(elevation_key), elevation_key)
            if z is None:
                missing_z += 1
            elif lower <= z < upper:
                selected.append(row)
        result.append({"elevation_band_m": [lower, upper],
                       **continuous_metrics(selected, forecast_key=forecast_key,
                                            observation_key=observation_key),
                       "rows_without_elevation": missing_z})
    return result


def temperature_by_elevation_metrics(rows, *, bands_m):
    return metrics_by_elevation(rows, forecast_key="forecast_temperature_c",
        observation_key="observed_temperature_c", bands_m=bands_m)


def precipitation_by_elevation_metrics(rows, *, bands_m):
    return metrics_by_elevation(rows, forecast_key="forecast_precipitation_mm",
        observation_key="observed_precipitation_mm", bands_m=bands_m)


def snow_cover_metrics(rows):
    return continuous_metrics(rows, forecast_key="forecast_snow_cover_fraction",
        observation_key="observed_snow_cover_fraction", value_range=(0.0, 1.0))


def accumulation_bias(rows):
    return continuous_metrics(rows, forecast_key="forecast_accumulation_mm_we",
        observation_key="observed_accumulation_mm_we", value_range=(0.0, float("inf")))


def melt_bias(rows):
    return continuous_metrics(rows, forecast_key="forecast_melt_mm_we",
        observation_key="observed_melt_mm_we", value_range=(0.0, float("inf")))


def snow_loss_event_metrics(rows, *, probability_threshold):
    threshold = _number(probability_threshold, "probability_threshold")
    if threshold is None or not 0 <= threshold <= 1:
        raise ValueError("probability_threshold must be between 0 and 1")
    tp = fp = fn = tn = missing = 0
    brier, lead_times, missing_lead_times = 0.0, [], 0
    for row in _rows(rows):
        probability = _number(row.get("forecast_snow_loss_probability"),
                              "forecast_snow_loss_probability")
        observed = row.get("observed_snow_loss_event")
        if probability is None or observed is None:
            missing += 1
            continue
        if not 0 <= probability <= 1 or not isinstance(observed, bool):
            raise ValueError("event probability must be 0..1 and observation boolean")
        predicted = probability >= threshold
        if predicted and observed:
            tp += 1
            lead = _number(row.get("forecast_snow_loss_lead_time_hours"),
                           "forecast_snow_loss_lead_time_hours")
            if lead is None:
                missing_lead_times += 1
            elif lead < 0:
                raise ValueError("event lead time must be non-negative")
            else:
                lead_times.append(lead)
        elif predicted:
            fp += 1
        elif observed:
            fn += 1
        else:
            tn += 1
        brier += (probability - float(observed)) ** 2
    n = tp + fp + fn + tn
    if not n:
        return {"n": 0, "missing_pairs": missing, "brier_score": None,
                "pod": None, "far": None, "csi": None, "mean_lead_time_hours": None,
                "lead_time_n": 0, "status": "INSUFFICIENT_PAIRED_DATA"}
    return {"n": n, "missing_pairs": missing, "probability_threshold": threshold,
        "confusion": {"tp": tp, "fp": fp, "fn": fn, "tn": tn},
        "brier_score": brier/n, "pod": tp/(tp+fn) if tp+fn else None,
        "far": fp/(tp+fp) if tp+fp else None,
        "csi": tp/(tp+fp+fn) if tp+fp+fn else None,
        "mean_lead_time_hours": sum(lead_times)/len(lead_times) if lead_times else None,
        "lead_time_n": len(lead_times), "missing_lead_times": missing_lead_times,
        "status": "SCORED"}


def ensemble_interval_metrics(rows):
    covered, widths, median_errors = [], [], []
    missing = 0
    for row in _rows(rows):
        values = [_number(row.get(key), key) for key in
                  ("forecast_p10", "forecast_p50", "forecast_p90", "observed_value")]
        if any(value is None for value in values):
            missing += 1
            continue
        p10, p50, p90, observed = values
        if not p10 <= p50 <= p90:
            raise ValueError("ensemble quantiles must satisfy P10 <= P50 <= P90")
        covered.append(p10 <= observed <= p90)
        widths.append(p90-p10)
        median_errors.append(p50-observed)
    n = len(covered)
    if not n:
        return {"n": 0, "missing_pairs": missing, "p10_p90_coverage": None,
                "mean_interval_width": None, "p50_bias": None,
                "status": "INSUFFICIENT_PAIRED_DATA"}
    return {"n": n, "missing_pairs": missing,
            "p10_p90_coverage": sum(covered)/n,
            "mean_interval_width": sum(widths)/n,
            "p50_bias": sum(median_errors)/n, "status": "SCORED"}


def compare_reference_model(forecast_rows, reference_rows, *,
                             forecast_key, observation_key, case_key="case_id"):
    sources = (_rows(forecast_rows), _rows(reference_rows))
    maps = []
    for source in sources:
        indexed = {}
        for row in source:
            case = row.get(case_key)
            if case is None or case in indexed:
                raise ValueError("case identifiers must be present and unique")
            indexed[case] = row
        maps.append(indexed)
    forecast, reference = maps
    common = sorted(set(forecast) & set(reference), key=str)
    for case in common:
        model_observation = _number(forecast[case].get(observation_key), observation_key)
        reference_observation = _number(reference[case].get(observation_key), observation_key)
        if model_observation != reference_observation:
            raise ValueError("forecast and reference must use identical observations per case")
    model = continuous_metrics([forecast[k] for k in common],
        forecast_key=forecast_key, observation_key=observation_key)
    baseline = continuous_metrics([reference[k] for k in common],
        forecast_key=forecast_key, observation_key=observation_key)
    skill = None
    if model["rmse"] is not None and baseline["rmse"] not in (None, 0):
        skill = 1 - model["rmse"]/baseline["rmse"]
    return {"matched_cases": len(common),
        "forecast_only_cases": len(set(forecast)-set(reference)),
        "reference_only_cases": len(set(reference)-set(forecast)),
        "model": model, "reference": baseline, "rmse_skill_vs_reference": skill,
        "status": "SCORED" if common else "INSUFFICIENT_MATCHED_CASES"}


def temporal_forward_split(rows, *, cutoff_utc, time_key="forecast_issued_at_utc"):
    try:
        cutoff = datetime.fromisoformat(cutoff_utc.replace("Z", "+00:00"))
    except (TypeError, ValueError, AttributeError) as exc:
        raise ValueError("cutoff_utc must be ISO-8601") from exc
    if cutoff.tzinfo is None or cutoff.utcoffset() is None:
        raise ValueError("cutoff_utc must include timezone")
    train, test = [], []
    for row in _rows(rows):
        try:
            timestamp = datetime.fromisoformat(str(row.get(time_key)).replace("Z", "+00:00"))
        except (TypeError, ValueError):
            raise ValueError(f"{time_key} must be timezone-aware ISO-8601") from None
        if timestamp.tzinfo is None or timestamp.utcoffset() is None:
            raise ValueError(f"{time_key} must include timezone")
        (train if timestamp < cutoff else test).append(row)
    return train, test


def spatial_holdout_split(rows, *, holdout_groups, group_key="spatial_group_id"):
    holdout = set(holdout_groups)
    if not holdout or any(not isinstance(x, str) or not x for x in holdout):
        raise ValueError("holdout_groups must contain non-empty identifiers")
    train, test = [], []
    for row in _rows(rows):
        group = row.get(group_key)
        if not isinstance(group, str) or not group:
            raise ValueError(f"{group_key} must be a non-empty string")
        (test if group in holdout else train).append(row)
    if {r[group_key] for r in train} & {r[group_key] for r in test}:
        raise ArithmeticError("spatial groups leaked across train/test")
    return train, test
