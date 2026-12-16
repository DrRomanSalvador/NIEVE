#!/usr/bin/env python3
"""CERRA reanalysis-forced annual snowfall hindcast against published ERHIN totals.

This is a reanalysis-driven process baseline, NOT a weather forecast or snowpack-model
validation. It performs strict temporal, spatial and combined out-of-sample splits.
"""
from __future__ import annotations

import asyncio
import json
import math
import random
import statistics
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import certifi
import httpx
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OBS_PATH = ROOT / "data" / "erhin_published_annual_accumulation_2008_2013.json"
OUTPUT = Path("artifacts/cerra-erhin-annual-hindcast.json")
API = "https://archive-api.open-meteo.com/v1/archive"
START = "2008-10-01"
END = "2014-09-30"
USER_AGENT = "NivoFusion-Pyrenees-public-reanalysis-audit/1.0"


def expected_days(start: date, end: date) -> int:
    return (end - start).days + 1


def hydrological_year(day: date) -> int:
    return day.year if day.month >= 10 else day.year - 1


async def fetch_station(client: httpx.AsyncClient, station: dict, semaphore: asyncio.Semaphore) -> dict:
    variables = ("snowfall_sum", "precipitation_sum", "temperature_2m_mean", "wind_speed_10m_mean")
    params = {
        "latitude": str(station["lat"]),
        "longitude": str(station["lon"]),
        "start_date": START,
        "end_date": END,
        "daily": ",".join(variables),
        "models": "cerra",
        "timezone": "UTC",
        "cell_selection": "land",
    }
    last_error = None
    async with semaphore:
        for attempt in range(1, 4):
            try:
                response = await client.get(API, params=params)
                response.raise_for_status()
                payload = response.json()
                daily = payload.get("daily") or {}
                times = daily.get("time")
                arrays = {name: daily.get(name) for name in variables}
                if not isinstance(times, list) or any(
                    not isinstance(values, list) or len(values) != len(times)
                    for values in arrays.values()
                ):
                    raise ValueError("invalid_daily_cerra_arrays")
                totals = {year: {name: 0.0 for name in variables} for year in range(2008, 2014)}
                valid_days = {year: {name: 0 for name in variables} for year in range(2008, 2014)}
                missing_days = {year: {name: 0 for name in variables} for year in range(2008, 2014)}
                for index, raw_day in enumerate(times):
                    year = hydrological_year(date.fromisoformat(raw_day))
                    if year not in totals:
                        continue
                    for name in variables:
                        raw_value = arrays[name][index]
                        if raw_value is None or not isinstance(raw_value, (int, float)) or not math.isfinite(raw_value):
                            missing_days[year][name] += 1
                            continue
                        totals[year][name] += float(raw_value)
                        valid_days[year][name] += 1
                seasons = {}
                for year in range(2008, 2014):
                    season_start = date(year, 10, 1)
                    season_end = date(year + 1, 9, 30)
                    expected = expected_days(season_start, season_end)
                    means = {}
                    coverage = {}
                    for name in variables:
                        count = valid_days[year][name]
                        means[name] = totals[year][name] / count if count else None
                        coverage[name] = round(count / expected, 6)
                    seasons[str(year)] = {
                        "reanalysis_snowfall_sum_cm": round(totals[year]["snowfall_sum"], 3),
                        "reanalysis_precipitation_sum_mm": round(totals[year]["precipitation_sum"], 3),
                        "reanalysis_temperature_mean_c": round(means["temperature_2m_mean"], 3) if means["temperature_2m_mean"] is not None else None,
                        "reanalysis_wind_speed_mean_kmh": round(means["wind_speed_10m_mean"], 3) if means["wind_speed_10m_mean"] is not None else None,
                        "valid_days": valid_days[year],
                        "missing_days": missing_days[year],
                        "coverage_by_variable": coverage,
                        "expected_days": expected,
                        "coverage_fraction": min(coverage.values()),
                        "eligible": all(valid_days[year][name] == expected and missing_days[year][name] == 0 for name in variables),
                    }
                return {
                    "station_id": station["id"],
                    "station_name": station["name"],
                    "requested_coordinates": {"latitude": station["lat"], "longitude": station["lon"]},
                    "station_elevation_m": station["elevation_m"],
                    "model_grid": {
                        "latitude": payload.get("latitude"),
                        "longitude": payload.get("longitude"),
                        "elevation_m": payload.get("elevation"),
                        "elevation_bias_m": round(float(payload["elevation"]) - station["elevation_m"], 1)
                        if isinstance(payload.get("elevation"), (int, float)) else None,
                    },
                    "model": "CERRA",
                    "model_resolution": "5 km",
                    "daily_units": payload.get("daily_units"),
                    "seasons": seasons,
                    "http_status": response.status_code,
                    "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
                }
            except (httpx.HTTPError, ValueError, KeyError) as exc:
                last_error = exc
                if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code < 500:
                    break
                if attempt < 3:
                    await asyncio.sleep(attempt * 2)
        return {
            "station_id": station["id"],
            "station_name": station["name"],
            "status": "UNAVAILABLE",
            "error_type": type(last_error).__name__ if last_error else "UnknownError",
            "detail": str(last_error)[:300] if last_error else "no_response",
        }


def fit_linear(rows: list[dict]) -> tuple[float, float]:
    xs = [row["reanalysis_snowfall_sum_cm"] for row in rows]
    ys = [row["observed_accumulation_cm"] for row in rows]
    if len(rows) < 3:
        raise ValueError("insufficient_training_cases_for_linear_baseline")
    mean_x = sum(xs) / len(xs)
    mean_y = sum(ys) / len(ys)
    variance = sum((x - mean_x) ** 2 for x in xs)
    if variance <= 1e-12:
        return mean_y, 0.0
    slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys)) / variance
    intercept = mean_y - slope * mean_x
    return intercept, slope


def score(rows: list[dict]) -> dict:
    if not rows:
        return {"n": 0, "mae_cm": None, "rmse_cm": None, "bias_cm": None, "correlation": None}
    errors = [row["prediction_cm"] - row["observed_accumulation_cm"] for row in rows]
    xs = [row["prediction_cm"] for row in rows]
    ys = [row["observed_accumulation_cm"] for row in rows]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    den = math.sqrt(sum((x-mx)**2 for x in xs) * sum((y-my)**2 for y in ys))
    corr = sum((x-mx)*(y-my) for x,y in zip(xs,ys)) / den if den > 1e-12 else None
    return {
        "n": len(rows),
        "mae_cm": round(sum(abs(e) for e in errors) / len(errors), 3),
        "rmse_cm": round(math.sqrt(sum(e*e for e in errors) / len(errors)), 3),
        "bias_cm": round(sum(errors) / len(errors), 3),
        "correlation": round(corr, 4) if corr is not None else None,
    }


FEATURES = (
    "reanalysis_snowfall_sum_cm",
    "reanalysis_precipitation_sum_mm",
    "reanalysis_temperature_mean_c",
    "reanalysis_wind_speed_mean_kmh",
)


def fit_ridge(train: list[dict], alpha: float = 1.0) -> dict:
    if len(train) <= len(FEATURES) + 2:
        raise ValueError("insufficient_training_cases_for_multivariate_ridge")
    x = np.asarray([[row[name] for name in FEATURES] for row in train], dtype=float)
    y = np.asarray([row["observed_accumulation_cm"] for row in train], dtype=float)
    mean = x.mean(axis=0)
    scale = x.std(axis=0)
    scale[scale < 1e-8] = 1.0
    z = (x - mean) / scale
    design = np.column_stack([np.ones(len(z)), z])
    penalty = np.eye(design.shape[1]) * alpha
    penalty[0, 0] = 0.0
    coefficients = np.linalg.solve(design.T @ design + penalty, design.T @ y)
    return {
        "feature_names": list(FEATURES),
        "feature_mean": mean.tolist(),
        "feature_scale": scale.tolist(),
        "coefficients_standardized": coefficients.tolist(),
        "alpha": alpha,
    }


def predict_rows(train: list[dict], test: list[dict], label: str) -> dict:
    intercept, slope = fit_linear(train)
    ridge = fit_ridge(train, alpha=1.0)
    raw = [{**row, "prediction_cm": row["reanalysis_snowfall_sum_cm"]} for row in test]
    corrected = [{
        **row,
        "prediction_cm": max(0.0, intercept + slope * row["reanalysis_snowfall_sum_cm"]),
    } for row in test]
    x_test = np.asarray([[row[name] for name in FEATURES] for row in test], dtype=float)
    z_test = (x_test - np.asarray(ridge["feature_mean"])) / np.asarray(ridge["feature_scale"])
    design_test = np.column_stack([np.ones(len(z_test)), z_test])
    ridge_predictions = np.maximum(0.0, design_test @ np.asarray(ridge["coefficients_standardized"]))
    multivariate = [{**row, "prediction_cm": float(prediction)}
                    for row, prediction in zip(test, ridge_predictions)]
    return {
        "split": label,
        "training_cases": len(train),
        "test_cases": len(test),
        "training_scope": {
            "years": sorted({row["year"] for row in train}),
            "station_ids": sorted({row["station_id"] for row in train}),
        },
        "linear_bias_correction": {"intercept_cm": round(intercept, 4), "slope": round(slope, 6),
                                   "nonnegative_clipping": True},
        "multivariate_ridge": {
            "fit": ridge,
            "nonnegative_clipping": True,
            "metrics": score(multivariate),
            "cases": multivariate,
        },
        "raw_cerra": {"metrics": score(raw), "cases": raw},
        "train_only_linear_correction": {"metrics": score(corrected), "cases": corrected},
    }


def _valid(row: dict, fields: tuple[str, ...]) -> bool:
    return all(isinstance(row.get(name), (int, float)) and math.isfinite(row[name]) for name in fields)


def _aggregate_folds(folds: list[dict], key: str) -> dict:
    return score([case for fold in folds for case in fold[key]["cases"]])


def _split_groups(cases: list[dict], kind: str) -> list[tuple[str, list[dict], list[dict]]]:
    groups = []
    years = sorted({row["year"] for row in cases})
    stations = sorted({row["station_id"] for row in cases})
    if kind == "temporal":
        for year in (2012, 2013):
            train = [r for r in cases if r["year"] < year]
            test = [r for r in cases if r["year"] == year]
            groups.append((f"temporal_forward_{year}", train, test))
    elif kind == "spatial":
        for station in stations:
            train = [r for r in cases if r["station_id"] != station]
            test = [r for r in cases if r["station_id"] == station]
            groups.append((f"spatial_leave_station_out_{station}", train, test))
    elif kind == "combined":
        for year in (2012, 2013):
            for station in stations:
                train = [r for r in cases if r["year"] < year and r["station_id"] != station]
                test = [r for r in cases if r["year"] == year and r["station_id"] == station]
                groups.append((f"combined_{year}_{station}", train, test))
    else:
        raise ValueError(f"unknown split kind: {kind}")
    return groups


def _evaluate_feature_set(cases: list[dict], *, kind: str, feature_set: str) -> dict:
    coverage_names = {
        "reanalysis_snowfall_sum_cm": "snowfall_sum",
        "reanalysis_precipitation_sum_mm": "precipitation_sum",
        "reanalysis_temperature_mean_c": "temperature_2m_mean",
        "reanalysis_wind_speed_mean_kmh": "wind_speed_10m_mean",
    }
    if feature_set == "snowfall_only":
        required = ("reanalysis_snowfall_sum_cm",)
    elif feature_set == "multivariate_complete_case":
        required = FEATURES
    else:
        raise ValueError(f"unknown feature set: {feature_set}")

    def complete_for_features(row: dict) -> bool:
        coverage = row.get("coverage_by_variable") or {}
        return (_valid(row, required)
                and all(coverage.get(coverage_names[name]) == 1.0 for name in required)
                and isinstance(row.get("observed_accumulation_cm"), (int, float)))

    eligible = [r for r in cases if complete_for_features(r)]
    folds = []
    for label, train_all, test_all in _split_groups(eligible, kind):
        train = [r for r in train_all if _valid(r, required)]
        test = [r for r in test_all if _valid(r, required)]
        if len(train) < max(8, len(required) + 3) or not test:
            folds.append({"split": label, "training_cases": len(train),
                          "test_cases": len(test), "status": "INSUFFICIENT_SPLIT_DATA"})
            continue
        if feature_set == "snowfall_only":
            intercept, slope = fit_linear(train)
            raw = [{**r, "prediction_cm": r["reanalysis_snowfall_sum_cm"]} for r in test]
            corrected = [{**r, "prediction_cm": max(
                0.0, intercept + slope * r["reanalysis_snowfall_sum_cm"])} for r in test]
            folds.append({
                "split": label, "training_cases": len(train), "test_cases": len(test),
                "training_years": sorted({r["year"] for r in train}),
                "training_stations": sorted({r["station_id"] for r in train}),
                "raw_cerra": {"metrics": score(raw), "cases": raw},
                "train_only_linear_correction": {"metrics": score(corrected), "cases": corrected},
                "status": "SCORED",
            })
        else:
            result = predict_rows(train, test, label)
            folds.append({**result, "status": "SCORED"})
    valid_folds = [f for f in folds if f.get("status") == "SCORED"]
    if feature_set == "snowfall_only":
        return {
            "eligible_cases": len(eligible),
            "excluded_cases": len(cases) - len(eligible),
            "raw_cerra": _aggregate_folds(valid_folds, "raw_cerra"),
            "train_only_linear_correction": _aggregate_folds(valid_folds, "train_only_linear_correction"),
            "folds": folds,
        }
    return {
        "eligible_cases": len(eligible),
        "excluded_cases": len(cases) - len(eligible),
        "multivariate_ridge": {
            "metrics": score([c for f in valid_folds for c in f["multivariate_ridge"]["cases"]]),
            "cases": [c for f in valid_folds for c in f["multivariate_ridge"]["cases"]],
        },
        "folds": folds,
    }


def build_cases(observations: dict, station_results: list[dict]) -> list[dict]:
    by_station = {item["station_id"]: item for item in station_results if item.get("seasons")}
    cases = []
    for station in observations["stations"]:
        result = by_station.get(station["id"])
        if not result:
            continue
        for year in range(2008, 2014):
            obs = observations["annual_accumulation_cm"][str(year)][station["id"]]
            reanalysis = result["seasons"][str(year)]
            cases.append({
                "station_id": station["id"],
                "station_name": station["name"],
                "year": year,
                "observed_accumulation_cm": float(obs),
                "reanalysis_snowfall_sum_cm": reanalysis["reanalysis_snowfall_sum_cm"],
                "reanalysis_precipitation_sum_mm": reanalysis["reanalysis_precipitation_sum_mm"],
                "reanalysis_temperature_mean_c": reanalysis["reanalysis_temperature_mean_c"],
                "reanalysis_wind_speed_mean_kmh": reanalysis["reanalysis_wind_speed_mean_kmh"],
                "coverage_by_variable": reanalysis["coverage_by_variable"],
                "valid_days": reanalysis["valid_days"],
                "missing_days": reanalysis["missing_days"],
                "expected_days": reanalysis["expected_days"],
                "coverage_fraction": reanalysis["coverage_fraction"],
                "snowfall_eligible": reanalysis["coverage_by_variable"]["snowfall_sum"] == 1.0,
                "multivariate_eligible": (
                    _valid({
                        "reanalysis_snowfall_sum_cm": reanalysis["reanalysis_snowfall_sum_cm"],
                        "reanalysis_precipitation_sum_mm": reanalysis["reanalysis_precipitation_sum_mm"],
                        "reanalysis_temperature_mean_c": reanalysis["reanalysis_temperature_mean_c"],
                        "reanalysis_wind_speed_mean_kmh": reanalysis["reanalysis_wind_speed_mean_kmh"],
                    }, FEATURES)
                    and all(reanalysis["coverage_by_variable"][name] == 1.0 for name in (
                        "snowfall_sum", "precipitation_sum", "temperature_2m_mean",
                        "wind_speed_10m_mean",
                    ))
                ),
            })
    return cases



def _station_cluster_uncertainty(improvements_by_station: dict[str, list[float]]) -> dict:
    station_means = {
        station_id: statistics.mean(values)
        for station_id, values in improvements_by_station.items() if values
    }
    values = list(station_means.values())
    if len(values) < 2:
        return {
            "status": "INSUFFICIENT_STATION_CLUSTERS",
            "station_cluster_count": len(values),
        }
    wins = sum(value > 0 for value in values)
    ties = sum(value == 0 for value in values)
    non_tied = len(values) - ties
    if non_tied:
        lower_tail = sum(math.comb(non_tied, i) for i in range(wins + 1)) / (2 ** non_tied)
        upper_tail = sum(math.comb(non_tied, i) for i in range(wins, non_tied + 1)) / (2 ** non_tied)
        sign_test_p = min(1.0, 2 * min(lower_tail, upper_tail))
    else:
        sign_test_p = None
    seed = 20261216
    replicates = 5000
    rng = random.Random(seed)
    bootstrap_means = sorted(
        statistics.mean(rng.choice(values) for _ in range(len(values)))
        for _ in range(replicates)
    )
    return {
        "status": "EXPLORATORY_STATION_CLUSTER_UNCERTAINTY",
        "station_cluster_count": len(values),
        "stations_with_lower_absolute_error": wins,
        "station_ties": ties,
        "exact_two_sided_sign_test_p": round(sign_test_p, 6) if sign_test_p is not None else None,
        "mean_station_paired_mae_improvement_cm": round(statistics.mean(values), 3),
        "median_station_paired_mae_improvement_cm": round(statistics.median(values), 3),
        "station_cluster_bootstrap_ci95_cm": [
            round(bootstrap_means[int(0.025 * (replicates - 1))], 3),
            round(bootstrap_means[int(0.975 * (replicates - 1))], 3),
        ],
        "bootstrap_replicates": replicates,
        "bootstrap_seed": seed,
        "cluster_unit": "station_id; repeated years within each station remain together",
        "caveat": "Only ten station clusters; common year effects are not independently resampled. CI and sign test are exploratory, not confirmatory evidence.",
    }


def _paired_reference_comparison(model_cases: list[dict], reference_cases: list[dict], *, reference_method: str) -> dict:
    model_by_key = {(int(row["year"]), row["station_id"]): row for row in model_cases}
    reference_by_key = {(int(row["year"]), row["station_id"]): row for row in reference_cases}
    common = sorted(set(model_by_key) & set(reference_by_key))
    if not common:
        return {
            "status": "NO_PAIRED_CASES",
            "reference_method": reference_method,
            "model_case_count": len(model_cases),
            "reference_case_count": len(reference_cases),
            "paired_case_count": 0,
        }
    paired_model = []
    paired_reference = []
    improvements = []
    improvements_by_station = {}
    for key in common:
        model = model_by_key[key]
        reference = reference_by_key[key]
        observed_model = float(model["observed_accumulation_cm"])
        observed_reference = float(reference["observed_cm"])
        if not math.isclose(observed_model, observed_reference, rel_tol=0.0, abs_tol=1e-6):
            raise ValueError(f"paired_reference_observation_mismatch:{key}")
        model_row = {
            "year": key[0], "station_id": key[1],
            "observed_accumulation_cm": observed_model,
            "prediction_cm": float(model["prediction_cm"]),
        }
        reference_row = {
            "year": key[0], "station_id": key[1],
            "observed_accumulation_cm": observed_reference,
            "prediction_cm": float(reference["prediction_cm"]),
        }
        paired_model.append(model_row)
        paired_reference.append(reference_row)
        improvement = (
            abs(reference_row["prediction_cm"] - observed_reference)
            - abs(model_row["prediction_cm"] - observed_model)
        )
        improvements.append(improvement)
        improvements_by_station.setdefault(key[1], []).append(improvement)
    model_metrics = score(paired_model)
    reference_metrics = score(paired_reference)
    return {
        "status": "PAIRED_CASE_COMPARISON",
        "reference_method": reference_method,
        "model_case_count": len(model_cases),
        "reference_case_count": len(reference_cases),
        "paired_case_count": len(common),
        "model_metrics": model_metrics,
        "reference_metrics": reference_metrics,
        "mae_error_reduction_fraction_vs_reference": (
            round(1.0 - model_metrics["mae_cm"] / reference_metrics["mae_cm"], 4)
            if reference_metrics["mae_cm"] not in (None, 0) else None
        ),
        "rmse_error_reduction_fraction_vs_reference": (
            round(1.0 - model_metrics["rmse_cm"] / reference_metrics["rmse_cm"], 4)
            if reference_metrics["rmse_cm"] not in (None, 0) else None
        ),
        "mean_paired_mae_improvement_cm": round(sum(improvements) / len(improvements), 3),
        "median_paired_mae_improvement_cm": round(float(np.median(improvements)), 3),
        "fraction_cases_model_better": round(sum(value > 0 for value in improvements) / len(improvements), 4),
        "case_key": ["year", "station_id"],
        "same_observation_per_pair": True,
        "station_cluster_uncertainty": _station_cluster_uncertainty(improvements_by_station),
    }


def _build_reference_comparisons(
    temporal_raw: dict, temporal_multi: dict,
    spatial_raw: dict, spatial_multi: dict,
    combined_raw: dict, combined_multi: dict,
    baseline_report: dict | None,
) -> dict:
    if not isinstance(baseline_report, dict):
        return {"status": "BASELINE_REFERENCE_NOT_PROVIDED"}
    specifications = (
        ("temporal_forward_oos", "temporal_rolling_origin",
         temporal_raw, temporal_multi,
         "station-specific historical mean using prior years only"),
        ("spatial_leave_one_station_out", "spatial_leave_one_station_out",
         spatial_raw, spatial_multi,
         "inverse-distance interpolation from three other stations in the same year; spatial reference, not an advance forecast"),
        ("combined_spatiotemporal_oos", "combined_spatiotemporal_holdout",
         combined_raw, combined_multi,
         "inverse-distance mean of three nearest stations' climatology from prior years only"),
    )
    comparisons = {}
    for output_key, baseline_key, raw_result, multi_result, fallback_method in specifications:
        reference = baseline_report.get(baseline_key, {})
        reference_cases = reference.get("cases", [])
        reference_method = reference.get("method", fallback_method)
        raw_cases = [
            case for fold in raw_result["folds"] if fold.get("status") == "SCORED"
            for case in fold["raw_cerra"]["cases"]
        ]
        linear_cases = [
            case for fold in raw_result["folds"] if fold.get("status") == "SCORED"
            for case in fold["train_only_linear_correction"]["cases"]
        ]
        multi_cases = multi_result["multivariate_ridge"]["cases"]
        multi_keys = {(int(row["year"]), row["station_id"]) for row in multi_cases}
        common_reference_cases = [
            row for row in reference_cases
            if (int(row["year"]), row["station_id"]) in multi_keys
        ]
        raw_common = [
            row for row in raw_cases
            if (int(row["year"]), row["station_id"]) in multi_keys
        ]
        linear_common = [
            row for row in linear_cases
            if (int(row["year"]), row["station_id"]) in multi_keys
        ]
        comparisons[output_key] = {
            "reference_method": reference_method,
            "all_available_cases": {
                "raw_cerra_vs_reference": _paired_reference_comparison(
                    raw_cases, reference_cases, reference_method=reference_method),
                "train_only_linear_correction_vs_reference": _paired_reference_comparison(
                    linear_cases, reference_cases, reference_method=reference_method),
                "multivariate_ridge_vs_reference": _paired_reference_comparison(
                    multi_cases, reference_cases, reference_method=reference_method),
            },
            "common_multivariate_complete_cases": {
                "case_count": len(multi_keys),
                "raw_cerra_vs_reference": _paired_reference_comparison(
                    raw_common, common_reference_cases, reference_method=reference_method),
                "train_only_linear_correction_vs_reference": _paired_reference_comparison(
                    linear_common, common_reference_cases, reference_method=reference_method),
                "multivariate_ridge_vs_reference": _paired_reference_comparison(
                    multi_cases, common_reference_cases, reference_method=reference_method),
            },
        }
    return {
        "status": "PAIRED_OUT_OF_SAMPLE_REFERENCE_COMPARISONS_COMPLETED",
        "interpretation": "Retrospective CERRA reanalysis diagnostics compared with reference baselines on identical year-station cases; not archived-forecast skill.",
        "uncertainty_note": "Each paired model/reference comparison includes an exploratory station-cluster bootstrap interval and exact sign test. Only ten station clusters are available; common year effects are not independently resampled, so these are not confirmatory inferential results and require replication on a larger independent sample.",
        "comparisons": comparisons,
    }


def run_splits(cases: list[dict], baseline_report: dict | None = None) -> dict:
    # Each benchmark uses only rows complete for its own predictors. Missing features
    # are excluded, never imputed; one missing temperature day cannot discard a valid
    # snowfall-only case. Scores remain reanalysis-driven, not forecast skill.
    temporal_raw = _evaluate_feature_set(cases, kind="temporal", feature_set="snowfall_only")
    spatial_raw = _evaluate_feature_set(cases, kind="spatial", feature_set="snowfall_only")
    combined_raw = _evaluate_feature_set(cases, kind="combined", feature_set="snowfall_only")
    temporal_multi = _evaluate_feature_set(cases, kind="temporal", feature_set="multivariate_complete_case")
    spatial_multi = _evaluate_feature_set(cases, kind="spatial", feature_set="multivariate_complete_case")
    combined_multi = _evaluate_feature_set(cases, kind="combined", feature_set="multivariate_complete_case")
    return {
        "status": "REANALYSIS_DIAGNOSTIC_SCORED_WITH_FEATURE_SPECIFIC_COVERAGE",
        "target": "published annual ERHIN snow-depth accumulation derived from telenivometer daily depth changes (cm)",
        "forcing": "CERRA daily snowfall_sum reanalysis (cm); ancillary precipitation, temperature and wind are reanalysis covariates",
        "sample_accounting": {
            "paired_observation_reanalysis_cases": len(cases),
            "snowfall_only_complete_cases": temporal_raw["eligible_cases"],
            "multivariate_complete_cases": temporal_multi["eligible_cases"],
            "missingness_policy": "complete-case per predictor set; no imputation; coverage retained per row",
        },
        "temporal_forward_oos": {
            "test_years": [2012, 2013],
            "raw_cerra": temporal_raw["raw_cerra"],
            "train_only_linear_correction": temporal_raw["train_only_linear_correction"],
            "multivariate_ridge": temporal_multi["multivariate_ridge"],
            "folds_snowfall_only": temporal_raw["folds"],
            "folds_multivariate": temporal_multi["folds"],
        },
        "spatial_leave_one_station_out": {
            "station_count": len({r["station_id"] for r in cases}),
            "raw_cerra": spatial_raw["raw_cerra"],
            "train_only_linear_correction": spatial_raw["train_only_linear_correction"],
            "multivariate_ridge": spatial_multi["multivariate_ridge"],
            "folds_snowfall_only": spatial_raw["folds"],
            "folds_multivariate": spatial_multi["folds"],
        },
        "combined_spatiotemporal_oos": {
            "test_years": [2012, 2013],
            "raw_cerra": combined_raw["raw_cerra"],
            "train_only_linear_correction": combined_raw["train_only_linear_correction"],
            "multivariate_ridge": combined_multi["multivariate_ridge"],
            "folds_snowfall_only": combined_raw["folds"],
            "folds_multivariate": combined_multi["folds"],
        },
        "reference_comparisons": _build_reference_comparisons(
            temporal_raw, temporal_multi, spatial_raw, spatial_multi,
            combined_raw, combined_multi, baseline_report,
        ),
        "limitations": [
            "CERRA is a reanalysis, not a forecast; this is a retrospective process diagnostic, not operational forecast skill.",
            "CERRA snowfall_sum is not identical to the paper's accumulated daily snow-depth increments; no density conversion is applied.",
            "The 0.1-degree grid is about 9-11 km and cannot resolve individual pistes or local wind redistribution.",
            "The published ERHIN target has author-filled gaps (<5%) and is an annual aggregate, not a daily SWE/depth series.",
            "The linear correction and ridge are diagnostic baselines fitted only inside each training split; they are not the production snowpack model.",
            "Multivariate complete-case scores may have smaller N than snowfall-only scores; report both sample sizes and never compare them as if they were identical paired samples.",
            "This analysis does not validate melt, compaction, liquid water, rain-on-snow or snowpack evolution.",
        ],
    }


async def main() -> int:
    observations = json.loads(OBS_PATH.read_text(encoding="utf-8"))
    stations = observations["stations"]
    semaphore = asyncio.Semaphore(2)
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(60.0, connect=12.0),
        follow_redirects=True,
        verify=certifi.where(),
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
    ) as client:
        results = await asyncio.gather(*(fetch_station(client, station, semaphore) for station in stations))
    cases = build_cases(observations, results)
    baseline_path = Path("artifacts/erhin-annual-baseline-backtest.json")
    baseline_report = json.loads(baseline_path.read_text(encoding="utf-8")) if baseline_path.is_file() else None
    splits = run_splits(cases, baseline_report)
    report = {
        "source_id": "OPEN_METEO_CERRA_HISTORICAL_HINDCAST",
        "api": API,
        "license": "CC BY 4.0; attribution to Open-Meteo and underlying CERRA/Copernicus",
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "period": {"start": START, "end": END, "hydrological_years": "2008-2013, October-September"},
        "stations_requested": len(stations),
        "stations_available": sum(item.get("status") != "UNAVAILABLE" for item in results),
        "station_results": results,
        "paired_cases": len(cases),
        "oos_backtest": splits,
        "interpretation": "Reanalysis-driven annual accumulation hindcast only; not forecast skill and not snowpack model validation.",
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "stations_requested": report["stations_requested"],
        "stations_available": report["stations_available"],
        "paired_cases": report["paired_cases"],
        "status": splits.get("status"),
        "temporal_raw": splits.get("temporal_forward_oos", {}).get("raw_cerra"),
        "temporal_corrected": splits.get("temporal_forward_oos", {}).get("train_only_linear_correction"),
        "temporal_multivariate": splits.get("temporal_forward_oos", {}).get("multivariate_ridge"),
        "spatial_raw": splits.get("spatial_leave_one_station_out", {}).get("raw_cerra"),
        "spatial_corrected": splits.get("spatial_leave_one_station_out", {}).get("train_only_linear_correction"),
        "spatial_multivariate": splits.get("spatial_leave_one_station_out", {}).get("multivariate_ridge"),
        "combined_raw": splits.get("combined_spatiotemporal_oos", {}).get("raw_cerra"),
        "combined_corrected": splits.get("combined_spatiotemporal_oos", {}).get("train_only_linear_correction"),
        "combined_multivariate": splits.get("combined_spatiotemporal_oos", {}).get("multivariate_ridge"),
        "artifact": str(OUTPUT),
    }, ensure_ascii=False))
    return 0  # Blocked coverage is recorded in the artifact; it does not fabricate values or fail unrelated CI.


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
