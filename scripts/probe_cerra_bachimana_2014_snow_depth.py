#!/usr/bin/env python3
"""CERRA hourly snow-depth reanalysis at the candidate Bachimaña ERHIN point.

This is a retrospective reanalysis-to-field comparison only. The 2014 ERHIN
field-to-WMS station identity remains a candidate pending official code
crosswalk; the result is never admitted as predictor validation.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import math
import statistics
from datetime import date, datetime, timezone
from pathlib import Path

import certifi
import httpx

API = "https://archive-api.open-meteo.com/v1/archive"
USER_AGENT = "NivoFusion-Pyrenees-CERRA-point-audit/1.0"
START_DATE = "2014-02-21"
END_DATE = "2014-03-15"
TARGET_DATES = ("2014-02-22", "2014-03-14")


def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 6_371_000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi, dlambda = math.radians(lat2-lat1), math.radians(lon2-lon1)
    value = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlambda/2)**2
    return 2*radius*math.atan2(math.sqrt(value), math.sqrt(1-value))


async def main_async() -> dict:
    station_data = json.loads(Path("data/erhin_published_annual_accumulation_2008_2013.json").read_text(encoding="utf-8"))
    station = next(item for item in station_data["stations"] if item["id"] == "N004")
    field_payload = json.loads(Path("data/erhin_field_campaign_2013_2014.json").read_text(encoding="utf-8"))
    params = {
        "latitude": str(station["lat"]),
        "longitude": str(station["lon"]),
        "start_date": START_DATE,
        "end_date": END_DATE,
        "hourly": "snow_depth",
        "models": "cerra",
        "timezone": "UTC",
        "cell_selection": "land",
    }
    report = {
        "status": "UNAVAILABLE",
        "source": "Open-Meteo Historical Weather API / CERRA reanalysis",
        "api_url": API,
        "model": "CERRA",
        "model_resolution": "5 km",
        "station": station,
        "requested_period_utc": {"start": START_DATE, "end": END_DATE},
        "target_dates": list(TARGET_DATES),
        "data_class": "REANALYSIS_SNOW_DEPTH",
        "is_forecast": False,
        "field_source_status": field_payload.get("source_status"),
        "field_source_urls": field_payload.get("source_urls"),
        "field_crosswalk_status": "CANDIDATE_ONLY_OFFICIAL_CODE_CROSSWALK_NOT_ESTABLISHED",
        "eligible_for_predictor_validation": False,
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    try:
        async with httpx.AsyncClient(
            timeout=90,
            follow_redirects=True,
            headers={"User-Agent": USER_AGENT},
            verify=certifi.where(),
        ) as client:
            response = await client.get(API, params=params)
            report["http_status"] = response.status_code
            response.raise_for_status()
            report["response_sha256"] = hashlib.sha256(response.content).hexdigest()
            payload = response.json()
        hourly = payload.get("hourly") or {}
        times = hourly.get("time")
        depths = hourly.get("snow_depth")
        if not isinstance(times, list) or not isinstance(depths, list) or len(times) != len(depths):
            raise ValueError("cerra_hourly_snow_depth_array_missing_or_misaligned")
        units = (payload.get("hourly_units") or {}).get("snow_depth")
        if units not in {"m", "meter", "metre", "meters", "metres"}:
            raise ValueError(f"unexpected_cerra_snow_depth_units:{units}")
        grid_lat = payload.get("latitude")
        grid_lon = payload.get("longitude")
        grid_elevation = payload.get("elevation")
        if not isinstance(grid_lat, (int, float)) or not isinstance(grid_lon, (int, float)):
            raise ValueError("cerra_grid_coordinates_missing")
        report["model_grid"] = {
            "latitude": grid_lat,
            "longitude": grid_lon,
            "elevation_m": grid_elevation,
            "station_to_grid_distance_m": round(_haversine_m(
                float(station["lat"]), float(station["lon"]), float(grid_lat), float(grid_lon),
            ), 1),
            "elevation_bias_m": round(float(grid_elevation)-float(station["elevation_m"]), 1)
            if isinstance(grid_elevation, (int, float)) else None,
        }
        report["hourly_units"] = payload.get("hourly_units")
        results = []
        for day in TARGET_DATES:
            values = []
            for timestamp, raw_value in zip(times, depths):
                if timestamp.startswith(day) and isinstance(raw_value, (int, float)) and math.isfinite(raw_value):
                    values.append({"time_utc": timestamp, "snow_depth_m": float(raw_value), "snow_depth_cm": round(float(raw_value)*100, 1)})
            field = next((
                row
                for campaign in field_payload.get("campaigns", [])
                if campaign.get("measured_at") == day
                for row in campaign.get("observations", [])
                if row.get("station_code") == "6011"
            ), None)
            depths_cm = [item["snow_depth_cm"] for item in values]
            result = {
                "date": day,
                "hourly_valid_count": len(values),
                "hourly_values": values,
                "cerra_snow_depth_cm": {
                    "min": round(min(depths_cm), 1) if depths_cm else None,
                    "median": round(statistics.median(depths_cm), 1) if depths_cm else None,
                    "max": round(max(depths_cm), 1) if depths_cm else None,
                    "at_12z": next((item["snow_depth_cm"] for item in values if item["time_utc"].endswith("T12:00")), None),
                },
                "field_observation": {
                    "station_code": field.get("station_code"),
                    "station_name": field.get("station_name"),
                    "snow_depth_cm": field.get("snow_depth_cm"),
                    "relative_density": field.get("relative_density"),
                } if field else None,
                "comparison_status": "CANDIDATE_POINT_COMPARISON_ONLY" if field and values else "INSUFFICIENT_MATCHED_DATA",
                "time_alignment_note": "Field report gives a date but no measurement time; daily CERRA min/median/max are descriptive, not an exact time-matched validation.",
            }
            if field and depths_cm:
                field_depth = float(field["snow_depth_cm"])
                result["absolute_error_vs_daily_median_cm"] = round(abs(
                    result["cerra_snow_depth_cm"]["median"] - field_depth
                ), 1)
                result["field_depth_within_cerra_daily_range"] = (
                    result["cerra_snow_depth_cm"]["min"] <= field_depth <= result["cerra_snow_depth_cm"]["max"]
                )
                if result["cerra_snow_depth_cm"]["at_12z"] is not None:
                    result["absolute_error_vs_12z_cm"] = round(abs(
                        result["cerra_snow_depth_cm"]["at_12z"] - field_depth
                    ), 1)
            results.append(result)
        report["results"] = results
        report["status"] = "CERRA_REANALYSIS_POINT_SAMPLES_ACQUIRED" if any(x["hourly_valid_count"] for x in results) else "NO_VALID_SNOW_DEPTH_VALUES"
        report["limitations"] = [
            "CERRA is reanalysis, not a forecast or the NIEVE production snowpack model.",
            "Only two campaign dates at one candidate station; no statistical validation or calibration is possible.",
            "Field station code 6011 is not officially crosswalked to WMS telenivometer code TN.04.",
            "CERRA grid cell is approximately 5 km and is not the physical station footprint.",
            "The field report reuse terms remain under review.",
        ]
    except (httpx.HTTPError, ValueError, KeyError, StopIteration) as exc:
        report["status"] = "REQUEST_OR_DATA_VALIDATION_FAILED"
        report["error_type"] = type(exc).__name__
        report["detail"] = str(exc)[:500]
    return report


def main() -> int:
    report = asyncio.run(main_async())
    output = Path("artifacts/cerra-bachimana-2014-point-comparison.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": report["status"],
        "model_grid": report.get("model_grid"),
        "results": [{
            "date": item["date"],
            "hourly_valid_count": item["hourly_valid_count"],
            "cerra": item["cerra_snow_depth_cm"],
            "field": item["field_observation"],
            "absolute_error_vs_12z_cm": item.get("absolute_error_vs_12z_cm"),
        } for item in report.get("results", [])],
        "output": str(output),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
