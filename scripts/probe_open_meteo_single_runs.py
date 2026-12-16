#!/usr/bin/env python3
"""Read-only, run-preserving ECMWF IFS archive probe for ERHIN N003/N004 points.

The output retains the exact hourly payload and per-variable missingness. It is
forcing-data acquisition only: it is not an observation, hindcast score or
predictor validation.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import os


URL = "https://single-runs-api.open-meteo.com/v1/forecast"
RUNS = (
    "2025-01-15T00:00",
    "2025-01-15T06:00",
    "2025-01-15T12:00",
    "2025-01-15T18:00",
)
REQUIRED_FOR_ENGINE = (
    "temperature_2m",
    "precipitation",
    "rain",
    "snowfall",
    "shortwave_radiation",
)
REQUESTED_VARIABLES = REQUIRED_FOR_ENGINE + ("snow_depth", "wind_speed_10m")
EXPECTED_HOURS = 14 * 24


def _variable_summary(values: list) -> dict:
    numeric = [value for value in values if isinstance(value, (int, float)) and not isinstance(value, bool)]
    return {
        "count": len(values),
        "nonnull_count": len(numeric),
        "missing_count": len(values) - len(numeric),
        "coverage_fraction": round(len(numeric) / len(values), 6) if values else 0.0,
        "min": min(numeric) if numeric else None,
        "max": max(numeric) if numeric else None,
    }


def _validate_payload(payload: dict, run: str) -> tuple[dict, str]:
    hourly = payload.get("hourly")
    if not isinstance(hourly, dict):
        raise RuntimeError(f"single_run_hourly_missing:{run}")
    times = hourly.get("time")
    if not isinstance(times, list) or not times:
        raise RuntimeError(f"single_run_empty_hourly:{run}")
    if times[0] != run:
        raise RuntimeError(f"single_run_initialisation_mismatch:{run}:{times[0]}")
    if len(times) != EXPECTED_HOURS:
        raise RuntimeError(f"single_run_hour_count_mismatch:{run}:{len(times)}:{EXPECTED_HOURS}")
    if len(set(times)) != len(times) or times != sorted(times):
        raise RuntimeError(f"single_run_time_axis_invalid:{run}")
    summaries = {}
    for key in REQUESTED_VARIABLES:
        values = hourly.get(key)
        if not isinstance(values, list) or len(values) != len(times):
            raise RuntimeError(f"single_run_variable_missing_or_misaligned:{run}:{key}")
        summaries[key] = _variable_summary(values)
    required_complete = all(summaries[key]["coverage_fraction"] == 1.0 for key in REQUIRED_FOR_ENGINE)
    return summaries, "ENGINE_FORCING_COMPLETE" if required_complete else "PARTIAL_ENGINE_FORCING"


def main() -> None:
    import requests  # Installed by scripts/requirements-phase5.txt; keep backend tests dependency-free.

    root = Path(__file__).resolve().parents[1]
    station_file = root / "data" / "erhin_published_annual_accumulation_2008_2013.json"
    station_data = json.loads(station_file.read_text(encoding="utf-8"))
    stations = [item for item in station_data["stations"] if item["id"] in {"N003", "N004"}]
    if {item["id"] for item in stations} != {"N003", "N004"}:
        raise RuntimeError("required_erhin_station_metadata_missing")

    results = []
    for station in stations:
        for run in RUNS:
            params = {
                "latitude": station["lat"],
                "longitude": station["lon"],
                "models": "ecmwf_ifs",
                "hourly": ",".join(REQUESTED_VARIABLES),
                "timezone": "UTC",
                "forecast_days": 14,
                "cell_selection": "land",
                "run": run,
            }
            response = requests.get(URL, params=params, timeout=120)
            response.raise_for_status()
            payload = response.json()
            summaries, run_status = _validate_payload(payload, run)
            results.append({
                "station_id": station["id"],
                "station_name": station["name"],
                "station_coordinates": {
                    "latitude": station["lat"],
                    "longitude": station["lon"],
                    "elevation_m": station["elevation_m"],
                    "support": "ERHIN telenivometer point; not a ski-piste measurement",
                },
                "run_initialisation_utc": run,
                "first_valid_time_utc": payload["hourly"]["time"][0],
                "last_valid_time_utc": payload["hourly"]["time"][-1],
                "hour_count": len(payload["hourly"]["time"]),
                "model": "ecmwf_ifs",
                "model_elevation_m": payload.get("elevation"),
                "model_grid_latitude": payload.get("latitude"),
                "model_grid_longitude": payload.get("longitude"),
                "model_grid_elevation_bias_m": (
                    round(float(payload["elevation"]) - station["elevation_m"], 1)
                    if isinstance(payload.get("elevation"), (int, float)) else None
                ),
                "units": payload.get("hourly_units"),
                "variable_summary": summaries,
                "run_status": run_status,
                "response_sha256": hashlib.sha256(response.content).hexdigest(),
                "hourly": payload["hourly"],
            })

    complete = sum(item["run_status"] == "ENGINE_FORCING_COMPLETE" for item in results)
    status = "ENGINE_FORCING_COMPLETE" if complete == len(results) else "PARTIAL_DATA" if complete else "NO_COMPLETE_ENGINE_FORCING"
    output = Path(os.getenv("OPEN_METEO_PROBE_OUTPUT", "artifacts/open-meteo-single-runs-probe.json"))
    output.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "status": status,
        "source": URL,
        "provider": "Open-Meteo Single Runs API / ECMWF IFS HRES 9 km",
        "source_documentation": "https://open-meteo.com/en/docs/single-runs-api",
        "license": "CC BY 4.0; preserve attribution to Open-Meteo and underlying ECMWF model/provider under applicable terms",
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "expected_hours_per_run": EXPECTED_HOURS,
        "required_for_engine": list(REQUIRED_FOR_ENGINE),
        "requested_variables": list(REQUESTED_VARIABLES),
        "station_count": len(stations),
        "run_count": len(RUNS),
        "complete_engine_forcing_count": complete,
        "results": results,
        "notice": (
            "Archived NWP forcing only. Forecast fields are not observations. "
            "Missing values remain null. No interpolation or synthetic fallback is applied. "
            "A complete forcing bundle does not establish snowpack-model skill."
        ),
    }
    output.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": status,
        "station_count": len(stations),
        "run_count": len(RUNS),
        "result_count": len(results),
        "complete_engine_forcing_count": complete,
        "output": str(output),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
