#!/usr/bin/env python3
"""CERRA hourly snow-depth reanalysis at candidate ERHIN field sites.

This is a retrospective reanalysis-to-field comparison only. Exact name/elevation
matches are candidate crosswalks, not official station-code validation. The
result is never admitted as predictor validation.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import math
import statistics
from datetime import datetime, timezone
from pathlib import Path

import certifi
import httpx

API = "https://archive-api.open-meteo.com/v1/archive"
USER_AGENT = "NivoFusion-Pyrenees-CERRA-point-audit/1.1"
START_DATE = "2014-02-21"
END_DATE = "2014-03-15"
TARGET_DATES = ("2014-02-22", "2014-03-14")
# Exact station-name and elevation matches in the published station inventory.
# These remain candidates until the field-report code is officially crosswalked.
CANDIDATE_CROSSWALKS = {"N001": "3002", "N004": "6011"}


def find_field_observation(field_payload: dict, day: str, station_code: str):
    return next((
        row for campaign in field_payload.get("campaigns", [])
        if campaign.get("measured_at") == day
        for row in campaign.get("observations", [])
        if row.get("station_code") == station_code
        and row.get("observation_status") == "MEASURED"
        and row.get("instrument") == "Telenivómetro"
        and not row.get("name_conflict")
        and not row.get("quality_flag")
        and not row.get("source_conflict")
        and isinstance(row.get("snow_depth_cm"), (int, float))
    ), None)


def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 6_371_000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi, dlambda = math.radians(lat2-lat1), math.radians(lon2-lon1)
    value = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlambda/2)**2
    return 2*radius*math.atan2(math.sqrt(value), math.sqrt(1-value))


async def _probe_station(client, station, field_payload):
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
    result = {
        "station": station,
        "field_station_code_candidate": CANDIDATE_CROSSWALKS[station["id"]],
        "field_crosswalk_status": "CANDIDATE_NAME_AND_ELEVATION_MATCH_ONLY",
        "data_class": "REANALYSIS_SNOW_DEPTH",
        "is_forecast": False,
        "eligible_for_predictor_validation": False,
    }
    try:
        response = await client.get(API, params=params)
        result["http_status"] = response.status_code
        response.raise_for_status()
        result["response_sha256"] = hashlib.sha256(response.content).hexdigest()
        payload = response.json()
        hourly = payload.get("hourly") or {}
        times, depths = hourly.get("time"), hourly.get("snow_depth")
        if not isinstance(times, list) or not isinstance(depths, list) or len(times) != len(depths):
            raise ValueError("cerra_hourly_snow_depth_array_missing_or_misaligned")
        units = (payload.get("hourly_units") or {}).get("snow_depth")
        if units not in {"m", "meter", "metre", "meters", "metres"}:
            raise ValueError(f"unexpected_cerra_snow_depth_units:{units}")
        grid_lat, grid_lon, grid_elevation = payload.get("latitude"), payload.get("longitude"), payload.get("elevation")
        if not isinstance(grid_lat, (int, float)) or not isinstance(grid_lon, (int, float)):
            raise ValueError("cerra_grid_coordinates_missing")
        result["model_grid"] = {
            "latitude": grid_lat, "longitude": grid_lon, "elevation_m": grid_elevation,
            "station_to_grid_distance_m": round(_haversine_m(
                float(station["lat"]), float(station["lon"]), float(grid_lat), float(grid_lon),
            ), 1),
            "elevation_bias_m": round(float(grid_elevation)-float(station["elevation_m"]), 1)
            if isinstance(grid_elevation, (int, float)) else None,
        }
        result["hourly_units"] = payload.get("hourly_units")
        result["date_results"] = []
        field_code = CANDIDATE_CROSSWALKS[station["id"]]
        for day in TARGET_DATES:
            values = [
                {"time_utc": timestamp, "snow_depth_m": float(value),
                 "snow_depth_cm": round(float(value)*100, 1)}
                for timestamp, value in zip(times, depths)
                if timestamp.startswith(day) and isinstance(value, (int, float)) and math.isfinite(value)
            ]
            field = find_field_observation(field_payload, day, field_code)
            depths_cm = [item["snow_depth_cm"] for item in values]
            summary = {
                "min": round(min(depths_cm), 1) if depths_cm else None,
                "median": round(statistics.median(depths_cm), 1) if depths_cm else None,
                "max": round(max(depths_cm), 1) if depths_cm else None,
                "at_12z": next((item["snow_depth_cm"] for item in values if item["time_utc"].endswith("T12:00")), None),
            }
            item = {
                "date": day, "hourly_valid_count": len(values), "hourly_values": values,
                "cerra_snow_depth_cm": summary,
                "field_observation": {
                    "station_code": field.get("station_code"),
                    "station_name": field.get("station_name"),
                    "elevation_m": field.get("elevation_m"),
                    "snow_depth_cm": field.get("snow_depth_cm"),
                    "relative_density": field.get("relative_density"),
                } if field else None,
                "comparison_status": "CANDIDATE_POINT_COMPARISON_ONLY" if field and values else "INSUFFICIENT_MATCHED_DATA",
                "time_alignment_note": "Field report gives a date but no measurement time; daily CERRA statistics are descriptive, not exact time-matched validation.",
            }
            if field and depths_cm:
                field_depth = float(field["snow_depth_cm"])
                item["absolute_error_vs_daily_median_cm"] = round(abs(summary["median"]-field_depth), 1)
                item["field_depth_within_cerra_daily_range"] = summary["min"] <= field_depth <= summary["max"]
                if summary["at_12z"] is not None:
                    item["absolute_error_vs_12z_cm"] = round(abs(summary["at_12z"]-field_depth), 1)
            result["date_results"].append(item)
        result["status"] = "CERRA_REANALYSIS_POINT_SAMPLES_ACQUIRED" if any(x["hourly_valid_count"] for x in result["date_results"]) else "NO_VALID_SNOW_DEPTH_VALUES"
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        result["status"] = "REQUEST_OR_DATA_VALIDATION_FAILED"
        result["error_type"] = type(exc).__name__
        result["detail"] = str(exc)[:500]
    return result


async def main_async() -> dict:
    station_data = json.loads(Path("data/erhin_published_annual_accumulation_2008_2013.json").read_text(encoding="utf-8"))
    field_payload = json.loads(Path("data/erhin_field_campaign_2013_2014.json").read_text(encoding="utf-8"))
    stations = [item for item in station_data["stations"] if item["id"] in CANDIDATE_CROSSWALKS]
    report = {
        "status": "UNAVAILABLE",
        "source": "Open-Meteo Historical Weather API / CERRA reanalysis",
        "api_url": API, "model": "CERRA", "model_resolution": "5 km",
        "requested_period_utc": {"start": START_DATE, "end": END_DATE},
        "target_dates": list(TARGET_DATES),
        "data_class": "REANALYSIS_SNOW_DEPTH", "is_forecast": False,
        "field_source_status": field_payload.get("source_status"),
        "field_source_urls": field_payload.get("source_urls"),
        "candidate_station_count": len(stations),
        "eligible_for_predictor_validation": False,
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "limitations": [
            "CERRA is reanalysis, not a forecast or the NIEVE production snowpack model.",
            "Only two campaign dates and two candidate stations; no statistical validation or calibration is possible.",
            "Field station codes 3002 and 6011 are matched by name/elevation to inventory candidates; an official code crosswalk is not established.",
            "Field report gives dates but not measurement times; daily summaries are not exact time matches.",
            "CERRA grid cells are approximately 5 km and are not the physical station footprints.",
            "The field report reuse terms remain under review.",
        ],
    }
    async with httpx.AsyncClient(
        timeout=90, follow_redirects=True,
        headers={"User-Agent": USER_AGENT}, verify=certifi.where(),
    ) as client:
        report["candidate_results"] = [
            await _probe_station(client, station, field_payload) for station in stations
        ]
    acquired = sum(item.get("status") == "CERRA_REANALYSIS_POINT_SAMPLES_ACQUIRED" for item in report["candidate_results"])
    report["status"] = "CERRA_REANALYSIS_CANDIDATE_SAMPLES_ACQUIRED" if acquired else "NO_VALID_CANDIDATE_SAMPLES"
    return report


def main() -> int:
    report = asyncio.run(main_async())
    output = Path("artifacts/cerra-erhin-2014-point-comparisons.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": report["status"],
        "candidate_results": [{
            "station": item["station"]["id"], "status": item["status"],
            "model_grid": item.get("model_grid"),
            "dates": [{
                "date": day["date"], "hourly_valid_count": day["hourly_valid_count"],
                "cerra": day["cerra_snow_depth_cm"], "field": day["field_observation"],
                "absolute_error_vs_12z_cm": day.get("absolute_error_vs_12z_cm"),
            } for day in item.get("date_results", [])],
        } for item in report["candidate_results"]],
        "output": str(output),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
