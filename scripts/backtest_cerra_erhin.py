#!/usr/bin/env python3
"""CERRA reanalysis-forced annual snowfall hindcast against published ERHIN totals.

This is a reanalysis-driven process baseline, NOT a weather forecast or snowpack-model
validation. It performs strict temporal, spatial and combined out-of-sample splits.
"""
from __future__ import annotations

import asyncio
import json
import math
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
                "coverage_fraction": reanalysis["coverage_fraction"],
                "eligible": reanalysis["eligible"],
            })
    return cases


def run_splits(cases: list[dict]) -> dict:
    eligible = [row for row in cases if row["eligible"]]
    if len(eligible) != 60:
        return {
            "status": "BLOCKED_INCOMPLETE_REANALYSIS_COVERAGE",
            "eligible_cases": len(eligible),
            "expected_cases": 60,
            "missing_cases": [row for row in cases if not row["eligible"]],
        }
    temporal = []
    for year in (2012, 2013):
        train = [row for row in eligible if row["year"] < year]
        test = [row for row in eligible if row["year"] == year]
        temporal.append(predict_rows(train, test, f"temporal_forward_{year}"))
    spatial = []
    for station_id in sorted({row["station_id"] for row in eligible}):
        train = [row for row in eligible if row["station_id"] != station_id]
        test = [row for row in eligible if row["station_id"] == station_id]
        spatial.append(predict_rows(train, test, f"spatial_leave_station_out_{station_id}"))
    combined = []
    for year in (2012, 2013):
        for station_id in sorted({row["station_id"] for row in eligible}):
            train = [row for row in eligible if row["year"] < year and row["station_id"] != station_id]
            test = [row for row in eligible if row["year"] == year and row["station_id"] == station_id]
            combined.append(predict_rows(train, test, f"combined_{year}_{station_id}"))
    def aggregate(items: list[dict], model_key: str) -> dict:
        flat = [case for item in items for case in item[model_key]["cases"]]
        return score(flat)
    return {
        "status": "REANALYSIS_HINDCAST_OOS_COMPLETED",
        "target": "published annual ERHIN snow-depth accumulation derived from telenivometer daily depth changes (cm)",
        "forcing": "CERRA daily snowfall_sum reanalysis (cm)",
        "temporal_forward_oos": {
            "test_years": [2012, 2013],
            "raw_cerra": aggregate(temporal, "raw_cerra"),
            "train_only_linear_correction": aggregate(temporal, "train_only_linear_correction"),
            "multivariate_ridge": aggregate(temporal, "multivariate_ridge"),
            "folds": temporal,
        },
        "spatial_leave_one_station_out": {
            "station_count": len(spatial),
            "raw_cerra": aggregate(spatial, "raw_cerra"),
            "train_only_linear_correction": aggregate(spatial, "train_only_linear_correction"),
            "multivariate_ridge": aggregate(spatial, "multivariate_ridge"),
            "folds": spatial,
        },
        "combined_spatiotemporal_oos": {
            "test_years": [2012, 2013],
            "raw_cerra": aggregate(combined, "raw_cerra"),
            "train_only_linear_correction": aggregate(combined, "train_only_linear_correction"),
            "multivariate_ridge": aggregate(combined, "multivariate_ridge"),
            "folds": combined,
        },
        "limitations": [
            "CERRA is a reanalysis, not a forecast; this is a forcing-driven hindcast, not operational forecast skill.",
            "CERRA snowfall_sum is not identical to the paper's accumulated daily snow-depth increments; no density conversion is applied.",
            "The 0.1-degree grid is about 9-11 km and cannot resolve individual pistes or local wind redistribution.",
            "The published ERHIN target has author-filled gaps (<5%) and is an annual aggregate, not a daily SWE/depth series.",
            "This baseline does not validate melt, compaction, liquid water, rain-on-snow or snowpack evolution.",
            "The linear correction is a separate baseline fitted only on each training split; it is not the production snowpack model.",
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
    splits = run_splits(cases)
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
