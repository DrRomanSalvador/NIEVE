#!/usr/bin/env python3
"""Read-only, run-preserving ECMWF IFS archive probe for ERHIN N002/N004 points.

The output retains the exact hourly payload and per-variable missingness. It is
forcing-data acquisition only: it is not an observation, hindcast score or
predictor validation.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path
import os


URL = "https://single-runs-api.open-meteo.com/v1/forecast"
RUN_DATES = ("2025-01-15", "2025-03-25", "2026-05-06")
RUNS = tuple(f"{day}T{hour:02d}:00" for day in RUN_DATES for hour in (0, 6, 12, 18))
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


def _validate_payload(payload: dict, run: str, expected_start: str | None = None) -> tuple[dict, str]:
    hourly = payload.get("hourly")
    if not isinstance(hourly, dict):
        raise RuntimeError(f"single_run_hourly_missing:{run}")
    times = hourly.get("time")
    if not isinstance(times, list) or not times:
        raise RuntimeError(f"single_run_empty_hourly:{run}")
    expected_start = expected_start or run
    if times[0] != expected_start:
        raise RuntimeError(f"single_run_initialisation_mismatch:{expected_start}:{times[0]}")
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
    stations = [item for item in station_data["stations"] if item["id"] in {"N002", "N004"}]
    if {item["id"] for item in stations} != {"N002", "N004"}:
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
            item = {
                "station_id": station["id"],
                "station_name": station["name"],
                "station_coordinates": {
                    "latitude": station["lat"],
                    "longitude": station["lon"],
                    "elevation_m": station["elevation_m"],
                    "support": "ERHIN telenivometer point; not a ski-piste measurement",
                },
                "run_initialisation_utc": run,
                "model": "ecmwf_ifs",
            }
            try:
                response = requests.get(URL, params=params, timeout=120)
                item["http_status"] = response.status_code
                response.raise_for_status()
                payload = response.json()
                summaries, run_status = _validate_payload(payload, run)
                item.update({
                    "first_valid_time_utc": payload["hourly"]["time"][0],
                    "last_valid_time_utc": payload["hourly"]["time"][-1],
                    "hour_count": len(payload["hourly"]["time"]),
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
            except requests.RequestException as exc:
                item["run_status"] = "REQUEST_FAILED"
                item["error_type"] = type(exc).__name__
                if getattr(exc, "response", None) is not None:
                    item["response_excerpt"] = exc.response.text[:500]
            except (ValueError, RuntimeError) as exc:
                item["run_status"] = "INVALID_PAYLOAD"
                item["error_type"] = type(exc).__name__
                item["detail"] = str(exc)[:500]
            results.append(item)

    # Separate diagnostic for the 00/12 UTC cycles: precipitation is a
    # preceding-hour accumulation, so the value at the exact model
    # initialisation timestamp is structurally unavailable. Request the
    # subsequent 336 hours explicitly; no values are imputed.
    post_initialization_results = []
    for station in stations:
        for day in RUN_DATES:
            for hour in (0, 12):
                run = f"{day}T{hour:02d}:00"
                expected_start = (datetime.fromisoformat(run) + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M")
                params = {
                    "latitude": station["lat"],
                    "longitude": station["lon"],
                    "models": "ecmwf_ifs",
                    "hourly": ",".join(REQUESTED_VARIABLES),
                    "timezone": "UTC",
                    "forecast_hours": EXPECTED_HOURS,
                    "start_hour": expected_start,
                    "cell_selection": "land",
                    "run": run,
                }
                item = {
                    "station_id": station["id"],
                    "station_name": station["name"],
                    "run_initialisation_utc": run,
                    "requested_start_hour_utc": expected_start,
                    "model": "ecmwf_ifs",
                    "window_semantics": "post_initialisation_336_hour_forcing_window",
                }
                try:
                    response = requests.get(URL, params=params, timeout=120)
                    item["http_status"] = response.status_code
                    response.raise_for_status()
                    payload = response.json()
                    summaries, run_status = _validate_payload(payload, run, expected_start)
                    item.update({
                        "first_valid_time_utc": payload["hourly"]["time"][0],
                        "last_valid_time_utc": payload["hourly"]["time"][-1],
                        "hour_count": len(payload["hourly"]["time"]),
                        "model_elevation_m": payload.get("elevation"),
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
                except requests.RequestException as exc:
                    item["run_status"] = "REQUEST_FAILED"
                    item["error_type"] = type(exc).__name__
                    if getattr(exc, "response", None) is not None:
                        item["response_excerpt"] = exc.response.text[:500]
                except (ValueError, RuntimeError) as exc:
                    item["run_status"] = "INVALID_PAYLOAD"
                    item["error_type"] = type(exc).__name__
                    item["detail"] = str(exc)[:500]
                post_initialization_results.append(item)

    post_initialization_complete = sum(
        item.get("run_status") == "ENGINE_FORCING_COMPLETE"
        for item in post_initialization_results
    )
    complete = sum(item.get("run_status") == "ENGINE_FORCING_COMPLETE" for item in results)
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
        "run_dates": list(RUN_DATES),
        "run_count": len(RUNS),
        "expected_result_count": len(stations) * len(RUNS),
        "complete_engine_forcing_count": complete,
        "post_initialization_window_count": len(post_initialization_results),
        "post_initialization_complete_forcing_count": post_initialization_complete,
        "post_initialization_results": post_initialization_results,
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
        "post_initialization_window_count": len(post_initialization_results),
        "post_initialization_complete_forcing_count": post_initialization_complete,
        "output": str(output),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
