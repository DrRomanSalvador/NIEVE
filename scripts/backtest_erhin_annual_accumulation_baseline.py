#!/usr/bin/env python3
"""OOS baseline audit for published ERHIN annual snowfall aggregates.

This is a climatology/interpolation benchmark, not an ECMWF forecast or snowpack-model
skill score. It uses no synthetic observations and has explicit temporal/spatial splits.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data" / "erhin_published_annual_accumulation_2008_2013.json"
OUTPUT = Path("artifacts/erhin-annual-baseline-backtest.json")


def haversine_km(a: dict, b: dict) -> float:
    radius = 6371.0088
    lat1, lat2 = math.radians(a["lat"]), math.radians(b["lat"])
    dlat = lat2 - lat1
    dlon = math.radians(b["lon"] - a["lon"])
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(h))


def metrics(rows: list[dict]) -> dict:
    if not rows:
        return {"n": 0, "mae_cm": None, "rmse_cm": None, "bias_cm": None}
    errors = [row["prediction_cm"] - row["observed_cm"] for row in rows]
    return {
        "n": len(rows),
        "mae_cm": round(sum(abs(x) for x in errors) / len(errors), 3),
        "rmse_cm": round(math.sqrt(sum(x * x for x in errors) / len(errors)), 3),
        "bias_cm": round(sum(errors) / len(errors), 3),
    }


def run_backtest(data: dict) -> dict:
    years = sorted(int(year) for year in data["annual_accumulation_cm"])
    stations = data["stations"]
    values = data["annual_accumulation_cm"]
    if len(stations) != 10 or len(years) != 6:
        raise ValueError("published ERHIN benchmark dimensions changed; review before scoring")
    station_ids = {station["id"] for station in stations}
    for year in years:
        if set(values[str(year)]) != station_ids:
            raise ValueError(f"station coverage mismatch for {year}")

    temporal, spatial, combined = [], [], []
    for year in years:
        train_years = [candidate for candidate in years if candidate < year]
        for station in stations:
            sid = station["id"]
            observed = values[str(year)][sid]
            neighbors = sorted(
                (other for other in stations if other["id"] != sid),
                key=lambda other: haversine_km(station, other),
            )[:3]
            weights = [1 / max(haversine_km(station, other), 0.1) ** 2 for other in neighbors]
            prediction_spatial = sum(
                values[str(year)][other["id"]] * weight
                for other, weight in zip(neighbors, weights)
            ) / sum(weights)
            spatial.append({
                "year": year, "station_id": sid,
                "neighbor_station_ids": [other["id"] for other in neighbors],
                "prediction_cm": prediction_spatial, "observed_cm": observed,
            })

            if len(train_years) < 4:
                continue
            prediction_temporal = sum(values[str(y)][sid] for y in train_years) / len(train_years)
            temporal.append({
                "year": year, "station_id": sid, "train_years": train_years,
                "prediction_cm": prediction_temporal, "observed_cm": observed,
            })

            neighbor_climatologies = [
                sum(values[str(y)][other["id"]] for y in train_years) / len(train_years)
                for other in neighbors
            ]
            prediction_combined = sum(
                value * weight for value, weight in zip(neighbor_climatologies, weights)
            ) / sum(weights)
            combined.append({
                "year": year, "station_id": sid, "train_years": train_years,
                "neighbor_station_ids": [other["id"] for other in neighbors],
                "prediction_cm": prediction_combined, "observed_cm": observed,
            })

    return {
        "status": "BASELINE_BACKTEST_COMPLETED",
        "source_id": data["source_id"],
        "source_doi": data["doi"],
        "period_years": years,
        "station_count": len(stations),
        "temporal_rolling_origin": {
            "method": "station-specific historical mean using prior years only",
            "test_years": [2012, 2013],
            "metrics": metrics(temporal),
            "cases": temporal,
        },
        "spatial_leave_one_station_out": {
            "method": "inverse-distance weighted interpolation from three other stations in same year",
            "test_years": years,
            "metrics": metrics(spatial),
            "cases": spatial,
        },
        "combined_spatiotemporal_holdout": {
            "method": "inverse-distance weighted mean of three nearest stations' climatology from prior years only",
            "test_years": [2012, 2013],
            "metrics": metrics(combined),
            "cases": combined,
        },
        "interpretation": [
            "These are out-of-sample baselines on published annual snowfall accumulation aggregates.",
            "Spatial interpolation uses other stations' same-year observed totals; it is not an advance forecast.",
            "The combined holdout excludes both the target station and target year from predictor construction.",
            "No archived ECMWF forecast is paired with these 2008-2013 aggregates.",
            "This does not validate snow depth evolution, SWE, melt, rain-on-snow or piste-level conditions.",
            "Do not calibrate or integrate the physical snowpack model from this benchmark alone.",
        ],
    }


def main() -> int:
    data = json.loads(DATA.read_text(encoding="utf-8"))
    report = run_backtest(data)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": report["status"],
        "stations": report["station_count"],
        "period": report["period_years"],
        "temporal": report["temporal_rolling_origin"]["metrics"],
        "spatial": report["spatial_leave_one_station_out"]["metrics"],
        "combined": report["combined_spatiotemporal_holdout"]["metrics"],
        "interpretation": report["interpretation"],
        "artifact": str(OUTPUT),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
