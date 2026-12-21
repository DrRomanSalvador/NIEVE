"""Leakage-safe verification metrics for snow and mountain-weather forecasts.
Evaluates paired forecasts and independent observations; never trains or calibrates
the production model. Missing values are counted, never imputed as zero.
"""
from __future__ import annotations
import json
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
    if not math.isfinite(value):
        raise ValueError(f"{field} must be finite; use null only for genuinely missing data")
    return value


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


def temporal_forward_split(rows, *, cutoff_utc, time_key="forecast_issued_at_utc",
                         group_key=None):
    """Split forward in time, optionally keeping whole storm/event groups together.

    When group_key is supplied, every row in a group is assigned to test if any
    row in that group is on/after the cutoff. This prevents a storm/event whose
    records straddle the cutoff from leaking into both train and test.
    """
    if not isinstance(cutoff_utc, str):
        raise ValueError("cutoff_utc must be ISO-8601 text")
    try:
        cutoff = datetime.fromisoformat(cutoff_utc.replace("Z", "+00:00"))
    except (TypeError, ValueError, AttributeError) as exc:
        raise ValueError("cutoff_utc must be ISO-8601") from exc
    if cutoff.tzinfo is None or cutoff.utcoffset() is None:
        raise ValueError("cutoff_utc must include timezone")
    if group_key is not None and (
        not isinstance(group_key, str) or not group_key or group_key == time_key
    ):
        raise ValueError("group_key must be a non-empty field name distinct from time_key")

    parsed = []
    group_is_test = {}
    for row in _rows(rows):
        raw_timestamp = row.get(time_key)
        if not isinstance(raw_timestamp, str):
            raise ValueError(f"{time_key} must be timezone-aware ISO-8601 text")
        try:
            timestamp = datetime.fromisoformat(raw_timestamp.replace("Z", "+00:00"))
        except (TypeError, ValueError):
            raise ValueError(f"{time_key} must be timezone-aware ISO-8601") from None
        if timestamp.tzinfo is None or timestamp.utcoffset() is None:
            raise ValueError(f"{time_key} must include timezone")
        group = None
        if group_key is not None:
            group = row.get(group_key)
            if not isinstance(group, str) or not group.strip():
                raise ValueError(f"{group_key} must be a non-empty string")
            group_is_test[group] = group_is_test.get(group, False) or timestamp >= cutoff
        parsed.append((row, timestamp, group))

    train, test = [], []
    for row, timestamp, group in parsed:
        is_test = group_is_test[group] if group_key is not None else timestamp >= cutoff
        (test if is_test else train).append(row)
    if group_key is not None:
        train_groups = {row[group_key] for row in train}
        test_groups = {row[group_key] for row in test}
        if train_groups & test_groups:
            raise ArithmeticError("temporal event groups leaked across train/test")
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


def precipitation_verification_metrics(
    rows, *, occurrence_threshold_mm=1.0,
    forecast_key="forecast_precipitation_mm",
    observation_key="observed_precipitation_mm",
):
    """Separate precipitation occurrence skill from conditional intensity error."""
    threshold = _number(occurrence_threshold_mm, "occurrence_threshold_mm")
    if threshold is None or threshold <= 0:
        raise ValueError("occurrence_threshold_mm_must_be_positive")
    paired, intensity_rows, missing = [], [], 0
    tp = fp = fn = tn = 0
    for row in _rows(rows):
        forecast = _number(row.get(forecast_key), forecast_key)
        observed = _number(row.get(observation_key), observation_key)
        if forecast is None or observed is None:
            missing += 1
            continue
        if forecast < 0 or observed < 0:
            raise ValueError("precipitation_amounts_must_be_non_negative")
        paired.append({forecast_key: forecast, observation_key: observed})
        if observed >= threshold:
            intensity_rows.append({forecast_key: forecast, observation_key: observed})
        forecast_event, observed_event = forecast >= threshold, observed >= threshold
        if forecast_event and observed_event:
            tp += 1
        elif forecast_event:
            fp += 1
        elif observed_event:
            fn += 1
        else:
            tn += 1
    n = tp + fp + fn + tn
    occurrence = {
        "n": n, "missing_pairs": missing, "threshold_mm": threshold,
        "confusion": {"tp": tp, "fp": fp, "fn": fn, "tn": tn},
        "pod": tp/(tp+fn) if tp+fn else None,
        "far": fp/(tp+fp) if tp+fp else None,
        "csi": tp/(tp+fp+fn) if tp+fp+fn else None,
        "frequency_bias": (tp+fp)/(tp+fn) if tp+fn else None,
        "status": "SCORED" if n else "INSUFFICIENT_PAIRED_DATA",
    }
    total_amount = continuous_metrics(
        paired, forecast_key=forecast_key, observation_key=observation_key,
        value_range=(0.0, float("inf")),
    )
    intensity = continuous_metrics(
        intensity_rows, forecast_key=forecast_key, observation_key=observation_key,
        value_range=(0.0, float("inf")),
    )
    return {"occurrence": occurrence, "all_amounts": total_amount,
            "observed_wet_cases_intensity": intensity}


def snow_cover_iou_metrics(
    rows, *, threshold=0.5,
    forecast_key="forecast_snow_cover_fraction",
    observation_key="observed_snow_cover_fraction",
):
    """Binary snow-cover classification from paired fractional cover values."""
    cutoff = _number(threshold, "threshold")
    if cutoff is None or not 0 <= cutoff <= 1:
        raise ValueError("snow_cover_threshold_must_be_between_zero_and_one")
    tp = fp = fn = tn = missing = 0
    for row in _rows(rows):
        forecast = _number(row.get(forecast_key), forecast_key)
        observed = _number(row.get(observation_key), observation_key)
        if forecast is None or observed is None:
            missing += 1
            continue
        if not 0 <= forecast <= 1 or not 0 <= observed <= 1:
            raise ValueError("snow_cover_fraction_must_be_between_zero_and_one")
        predicted, actual = forecast >= cutoff, observed >= cutoff
        if predicted and actual:
            tp += 1
        elif predicted:
            fp += 1
        elif actual:
            fn += 1
        else:
            tn += 1
    n = tp + fp + fn + tn
    union = tp + fp + fn
    precision = tp/(tp+fp) if tp+fp else None
    recall = tp/(tp+fn) if tp+fn else None
    return {
        "n": n, "missing_pairs": missing, "threshold": cutoff,
        "confusion": {"tp": tp, "fp": fp, "fn": fn, "tn": tn},
        "precision": precision, "recall": recall,
        "f1": (2*precision*recall/(precision+recall)
               if precision is not None and recall is not None and precision+recall else None),
        "iou": tp/union if union else None,
        "status": "SCORED" if n else "INSUFFICIENT_PAIRED_DATA",
    }


def fit_isotonic_probability_calibrator(
    training_rows, *, dataset_id,
    probability_key="forecast_snow_loss_probability",
    event_key="observed_snow_loss_event",
    case_key="case_id", min_samples=30,
):
    """Fit PAVA isotonic calibration on training data only; never reads test rows."""
    if not isinstance(dataset_id, str) or not dataset_id.strip():
        raise ValueError("calibration_training_dataset_id_required")
    if isinstance(min_samples, bool) or not isinstance(min_samples, int) or min_samples < 2:
        raise ValueError("calibration_min_samples_invalid")
    indexed, missing = {}, 0
    for row in _rows(training_rows):
        case_id = row.get(case_key)
        if case_id is None or str(case_id) in indexed:
            raise ValueError("calibration_training_case_ids_must_be_present_and_unique")
        probability = _number(row.get(probability_key), probability_key)
        event = row.get(event_key)
        if probability is None or event is None:
            missing += 1
            continue
        if not 0 <= probability <= 1 or not isinstance(event, bool):
            raise ValueError("calibration_probability_or_event_invalid")
        indexed[str(case_id)] = (probability, int(event))
    samples = sorted(indexed.values(), key=lambda item: item[0])
    positives = sum(event for _, event in samples)
    negatives = len(samples) - positives
    if len(samples) < min_samples or positives == 0 or negatives == 0:
        raise ValueError("calibration_training_sample_or_class_count_insufficient")

    blocks = []
    for probability, event in samples:
        if blocks and probability == blocks[-1]["upper"]:
            blocks[-1]["sum"] += event
            blocks[-1]["count"] += 1
        else:
            blocks.append({"lower": probability, "upper": probability,
                           "sum": event, "count": 1})
        while len(blocks) >= 2:
            left, right = blocks[-2], blocks[-1]
            if left["sum"]/left["count"] <= right["sum"]/right["count"]:
                break
            blocks[-2:] = [{
                "lower": left["lower"], "upper": right["upper"],
                "sum": left["sum"] + right["sum"],
                "count": left["count"] + right["count"],
            }]
    return {
        "status": "CALIBRATOR_FIT",
        "algorithm": "ISOTONIC_PAVA_V1",
        "training_dataset_id": dataset_id,
        "training_case_ids": sorted(indexed),
        "training_n": len(samples),
        "training_missing_pairs": missing,
        "training_positives": positives,
        "training_negatives": negatives,
        "upper_probability_thresholds": [block["upper"] for block in blocks],
        "calibrated_event_frequencies": [block["sum"]/block["count"] for block in blocks],
    }


def apply_isotonic_probability_calibrator(
    rows, calibrator, *, evaluation_dataset_id,
    probability_key="forecast_snow_loss_probability",
    case_key="case_id", output_key="calibrated_snow_loss_probability",
):
    """Apply a frozen training calibrator to a disjoint evaluation dataset."""
    if not isinstance(calibrator, Mapping) or calibrator.get("status") != "CALIBRATOR_FIT":
        raise ValueError("calibrator_not_fitted")
    if (not isinstance(evaluation_dataset_id, str) or not evaluation_dataset_id.strip()
            or evaluation_dataset_id == calibrator.get("training_dataset_id")):
        raise ValueError("calibration_evaluation_dataset_must_be_distinct")
    thresholds = calibrator.get("upper_probability_thresholds")
    frequencies = calibrator.get("calibrated_event_frequencies")
    if (not isinstance(thresholds, list) or not thresholds or not isinstance(frequencies, list)
            or len(thresholds) != len(frequencies)):
        raise ValueError("calibrator_schema_invalid")
    if (thresholds != sorted(thresholds) or frequencies != sorted(frequencies)
            or any(not 0 <= float(value) <= 1 for value in thresholds + frequencies)):
        raise ValueError("calibrator_monotonicity_invalid")
    training_ids = set(calibrator.get("training_case_ids", []))
    evaluation_ids = set()
    result = []
    for row in _rows(rows):
        case_id = row.get(case_key)
        normalized_case_id = str(case_id) if case_id is not None else ""
        if not normalized_case_id or normalized_case_id in evaluation_ids:
            raise ValueError("calibration_evaluation_case_ids_must_be_present_and_unique")
        evaluation_ids.add(normalized_case_id)
        if normalized_case_id in training_ids:
            raise ValueError("calibration_training_evaluation_case_overlap")
        probability = _number(row.get(probability_key), probability_key)
        if probability is None:
            result.append({**row, output_key: None})
            continue
        if not 0 <= probability <= 1:
            raise ValueError("calibration_probability_out_of_range")
        index = next((i for i, upper in enumerate(thresholds) if probability <= upper),
                     len(thresholds)-1)
        result.append({**row, output_key: float(frequencies[index])})
    return result


def probability_calibration_metrics(
    evaluation_rows, *, probability_key="calibrated_snow_loss_probability",
    event_key="observed_snow_loss_event", bins=10,
):
    """Reliability, Brier score and ECE on a held-out evaluation sample."""
    if isinstance(bins, bool) or not isinstance(bins, int) or bins < 2 or bins > 100:
        raise ValueError("calibration_bins_must_be_between_2_and_100")
    paired, missing = [], 0
    for row in _rows(evaluation_rows):
        probability = _number(row.get(probability_key), probability_key)
        event = row.get(event_key)
        if probability is None or event is None:
            missing += 1
            continue
        if not 0 <= probability <= 1 or not isinstance(event, bool):
            raise ValueError("calibration_evaluation_probability_or_event_invalid")
        paired.append((probability, int(event)))
    n = len(paired)
    if not n:
        return {"n": 0, "missing_pairs": missing, "brier_score": None,
                "brier_skill_vs_climatology": None, "ece": None,
                "reliability_bins": [], "status": "INSUFFICIENT_PAIRED_DATA"}
    base_rate = sum(event for _, event in paired)/n
    brier = sum((probability-event)**2 for probability, event in paired)/n
    climatology_brier = base_rate*(1-base_rate)
    reliability, weighted_gap = [], 0.0
    for index in range(bins):
        lower, upper = index/bins, (index+1)/bins
        selected = [(p, y) for p, y in paired
                    if lower <= p < upper or (index == bins-1 and p == 1.0)]
        if not selected:
            continue
        mean_probability = sum(p for p, _ in selected)/len(selected)
        event_frequency = sum(y for _, y in selected)/len(selected)
        gap = abs(mean_probability-event_frequency)
        weighted_gap += len(selected)/n*gap
        reliability.append({
            "probability_interval": [lower, upper],
            "n": len(selected),
            "mean_forecast_probability": mean_probability,
            "observed_event_frequency": event_frequency,
        })
    return {
        "n": n, "missing_pairs": missing, "event_base_rate": base_rate,
        "brier_score": brier,
        "brier_skill_vs_climatology": (1-brier/climatology_brier
                                       if climatology_brier > 0 else None),
        "ece": weighted_gap, "reliability_bins": reliability, "status": "SCORED",
    }


def _calibration_stratum_key(row, stratum_keys):
    values = {}
    for key in stratum_keys:
        if key not in row or row.get(key) is None:
            return None
        value = row.get(key)
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError("calibration_stratum_values_must_be_finite")
        if not isinstance(value, (str, int, float, bool)):
            raise ValueError("calibration_stratum_values_must_be_scalar")
        values[key] = value
    return json.dumps(values, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def fit_stratified_bias_calibrator(
    training_rows, *, dataset_id,
    forecast_key, observation_key,
    stratum_keys=("elevation_band", "lead_time_bucket"),
    method="additive", case_key="case_id", min_samples=30,
):
    """Fit a train-only, stratified additive or multiplicative bias correction."""
    if not isinstance(dataset_id, str) or not dataset_id.strip():
        raise ValueError("calibration_training_dataset_id_required")
    if not isinstance(forecast_key, str) or not forecast_key or not isinstance(observation_key, str) or not observation_key:
        raise ValueError("calibration_value_keys_required")
    if method not in ("additive", "multiplicative"):
        raise ValueError("calibration_continuous_method_invalid")
    if (not isinstance(stratum_keys, (tuple, list)) or not stratum_keys
            or any(not isinstance(key, str) or not key for key in stratum_keys)):
        raise ValueError("calibration_stratum_keys_required")
    if isinstance(min_samples, bool) or not isinstance(min_samples, int) or min_samples < 2:
        raise ValueError("calibration_min_samples_invalid")
    groups, training_ids, missing = {}, set(), 0
    for row in _rows(training_rows):
        case_id = row.get(case_key)
        if case_id is None or str(case_id) in training_ids:
            raise ValueError("calibration_training_case_ids_must_be_present_and_unique")
        training_ids.add(str(case_id))
        stratum = _calibration_stratum_key(row, stratum_keys)
        forecast = _number(row.get(forecast_key), forecast_key)
        observed = _number(row.get(observation_key), observation_key)
        if stratum is None or forecast is None or observed is None:
            missing += 1
            continue
        if method == "multiplicative" and (forecast < 0 or observed < 0):
            raise ValueError("multiplicative_calibration_values_must_be_non_negative")
        groups.setdefault(stratum, []).append((forecast, observed))
    fitted = []
    for stratum, pairs in sorted(groups.items()):
        if len(pairs) < min_samples:
            continue
        forecast_sum = sum(pair[0] for pair in pairs)
        observed_sum = sum(pair[1] for pair in pairs)
        correction = (
            sum(observed-forecast for forecast, observed in pairs)/len(pairs)
            if method == "additive"
            else observed_sum/forecast_sum if forecast_sum > 0 else None
        )
        if correction is None or not math.isfinite(correction):
            continue
        fitted.append({
            "stratum": json.loads(stratum),
            "n": len(pairs),
            "correction": float(correction),
        })
    if not fitted:
        raise ValueError("calibration_no_stratum_meets_minimum_sample_or_has_valid_correction")
    return {
        "status": "CONTINUOUS_CALIBRATOR_FIT",
        "algorithm": "STRATIFIED_MEAN_BIAS_V1" if method == "additive" else "STRATIFIED_RATIO_BIAS_V1",
        "method": method,
        "training_dataset_id": dataset_id,
        "training_case_ids": sorted(training_ids),
        "training_missing_or_unstratified_pairs": missing,
        "forecast_key": forecast_key,
        "observation_key": observation_key,
        "stratum_keys": list(stratum_keys),
        "min_samples_per_stratum": min_samples,
        "strata": fitted,
    }


def apply_stratified_bias_calibrator(
    rows, calibrator, *, evaluation_dataset_id,
    case_key="case_id", output_key="calibrated_forecast",
):
    """Apply frozen continuous corrections to a disjoint evaluation dataset."""
    if not isinstance(calibrator, Mapping) or calibrator.get("status") != "CONTINUOUS_CALIBRATOR_FIT":
        raise ValueError("continuous_calibrator_not_fitted")
    if (not isinstance(evaluation_dataset_id, str) or not evaluation_dataset_id.strip()
            or evaluation_dataset_id == calibrator.get("training_dataset_id")):
        raise ValueError("calibration_evaluation_dataset_must_be_distinct")
    method = calibrator.get("method")
    if method not in ("additive", "multiplicative"):
        raise ValueError("continuous_calibrator_schema_invalid")
    stratum_keys = calibrator.get("stratum_keys")
    strata = calibrator.get("strata")
    if not isinstance(stratum_keys, list) or not stratum_keys or not isinstance(strata, list):
        raise ValueError("continuous_calibrator_schema_invalid")
    lookup = {
        json.dumps(item["stratum"], sort_keys=True, separators=(",", ":"), ensure_ascii=False): float(item["correction"])
        for item in strata
    }
    training_ids = set(calibrator.get("training_case_ids", []))
    evaluation_ids = set()
    result = []
    for row in _rows(rows):
        case_id = row.get(case_key)
        normalized_case_id = str(case_id) if case_id is not None else ""
        if not normalized_case_id or normalized_case_id in evaluation_ids:
            raise ValueError("calibration_evaluation_case_ids_must_be_present_and_unique")
        evaluation_ids.add(normalized_case_id)
        if normalized_case_id in training_ids:
            raise ValueError("calibration_training_evaluation_case_overlap")
        forecast = _number(row.get(calibrator["forecast_key"]), calibrator["forecast_key"])
        stratum = _calibration_stratum_key(row, stratum_keys)
        if forecast is None or stratum is None or stratum not in lookup:
            result.append({**row, output_key: None, "calibration_status": "NO_MATCHING_STRATUM"})
            continue
        correction = lookup[stratum]
        corrected = forecast + correction if method == "additive" else forecast * correction
        result.append({
            **row, output_key: float(corrected),
            "calibration_status": "CALIBRATED",
            "calibration_method": calibrator["algorithm"],
        })
    return result
