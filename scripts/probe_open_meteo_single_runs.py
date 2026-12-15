#!/usr/bin/env python3
"""Public, read-only probe for run-preserving ECMWF IFS historical forecasts."""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import requests

URL = "https://single-runs-api.open-meteo.com/v1/forecast"
RUNS = ("2025-01-15T00:00", "2025-01-15T06:00")
PARAMS = {
    "latitude": 42.7625,
    "longitude": -0.3927778,
    "models": "ecmwf_ifs",
    "hourly": "temperature_2m,precipitation,snowfall,snow_depth,wind_speed_10m",
    "timezone": "UTC",
    "forecast_days": 7,
}

def main() -> None:
    results = []
    for run in RUNS:
        response = requests.get(URL, params={**PARAMS, "run": run}, timeout=90)
        response.raise_for_status()
        payload = response.json()
        hourly = payload.get("hourly") or {}
        times = hourly.get("time") or []
        if not times:
            raise RuntimeError(f"single_run_empty_hourly:{run}:{payload}")
        if times[0] != run:
            raise RuntimeError(f"single_run_initialisation_mismatch:{run}:{times[0]}")
        variables = {}
        for key in ("temperature_2m", "precipitation", "snowfall", "snow_depth", "wind_speed_10m"):
            values = hourly.get(key)
            if not isinstance(values, list) or len(values) != len(times):
                raise RuntimeError(f"single_run_variable_missing_or_misaligned:{run}:{key}")
            variables[key] = {
                "count": len(values),
                "nonnull_count": sum(v is not None for v in values),
                "min": min((v for v in values if isinstance(v, (int, float))), default=None),
                "max": max((v for v in values if isinstance(v, (int, float))), default=None),
            }
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
        results.append({
            "run_initialisation_utc": run,
            "first_valid_time_utc": times[0],
            "last_valid_time_utc": times[-1],
            "hour_count": len(times),
            "model": payload.get("generationtime_ms") and "ecmwf_ifs" or "ecmwf_ifs",
            "elevation_m": payload.get("elevation"),
            "timezone": payload.get("timezone"),
            "variables": variables,
            "response_sha256": hashlib.sha256(canonical).hexdigest(),
        })
    if len({item["run_initialisation_utc"] for item in results}) != len(RUNS):
        raise RuntimeError("single_run_cycles_not_distinct")
    output = Path(os.getenv("OPEN_METEO_PROBE_OUTPUT", "artifacts/open-meteo-single-runs-probe.json"))
    output.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "status": "TWO_DISTINCT_HISTORICAL_RUNS_AVAILABLE",
        "source": URL,
        "probed_at_utc": datetime.now(timezone.utc).isoformat(),
        "runs": results,
        "notice": "Source availability only; forecast values are not observations and this probe is not a skill validation.",
    }
    output.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"status": record["status"], "runs": results, "output": str(output)}, ensure_ascii=False))

if __name__ == "__main__":
    main()
