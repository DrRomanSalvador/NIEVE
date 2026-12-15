#!/usr/bin/env python3
"""One complete live ECMWF IFS/AIFS bundle probe; no persistence or production access."""
from __future__ import annotations

import argparse
import asyncio
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.ecmwf_open_data import SOURCE_ID, SOURCE_URL, fetch_ecmwf_open_data  # noqa: E402


def summarize(bundle: dict) -> dict:
    runs = []
    for run in bundle["runs"]:
        values = run["values"]
        runs.append({
            "model_id": run["model_id"],
            "transport_mirror": run["transport_mirror"],
            "model_family": run["model_family"],
            "stream": run["stream"],
            "product_type": run["product_type"],
            "member_count": len({row["member_id"] for row in values}),
            "members": sorted({row["member_id"] for row in values}),
            "parameters": sorted({row["parameter"] for row in values}),
            "lead_hours": sorted({int(row["step_end_hours"]) for row in values}),
            "value_count": len(values),
            "all_values_finite": all(
                isinstance(row["value"], (int, float))
                and not isinstance(row["value"], bool)
                and math.isfinite(float(row["value"]))
                for row in values
            ),
            "raw_bytes": run["raw_bytes"],
            "raw_sha256": run["raw_sha256"],
            "retrieved_at_utc": run["retrieved_at_utc"],
        })
    expected_counts = {
        ("ifs", "oper", "fc"): 42,
        ("aifs-single", "oper", "fc"): 42,
        ("ifs", "enfo", "pf"): 150,
    }
    for run in runs:
        key = (run["model_id"], run["stream"], run["product_type"])
        if run["value_count"] != expected_counts[key] or not run["all_values_finite"]:
            raise ValueError(f"live_product_completeness_failed:{key}:{run['value_count']}")
    ensemble = next(run for run in runs if run["stream"] == "enfo")
    if ensemble["member_count"] != 50 or ensemble["parameters"] != ["2t", "sf", "tp"]:
        raise ValueError("live_ensemble_member_or_parameter_completeness_failed")
    return {
        "status": "SINGLE_CYCLE_FULL_BUNDLE_PASS",
        "source_id": SOURCE_ID,
        "source_url": SOURCE_URL,
        "transport_mirror": bundle["transport_mirror"],
        "run_issued_at_utc": bundle["run_issued_at_utc"],
        "latest_cycles_utc": bundle["latest_cycles_utc"],
        "run_age_hours": bundle["run_age_hours"],
        "coordinates": bundle["coordinates"],
        "grid_resolution_degrees": bundle["grid_resolution_degrees"],
        "runs": runs,
        "interpretation": (
            "One complete live same-cycle IFS/AIFS/50-member IFS ensemble download "
            "and GRIB validation. This is not a three-cycle stability gate or skill validation."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--latitude", type=float, default=42.77)
    parser.add_argument("--longitude", type=float, default=-0.36)
    parser.add_argument("--output", type=Path, default=Path("artifacts/ecmwf-live-probe.json"))
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    try:
        bundle = asyncio.run(fetch_ecmwf_open_data(args.latitude, args.longitude))
        if bundle.get("status") != "AVAILABLE" or bundle.get("persistable") is not True:
            result = {
                "status": "FAIL",
                "source_id": SOURCE_ID,
                "source_url": SOURCE_URL,
                "provider_status": bundle.get("status", "UNKNOWN"),
                "details": {key: value for key, value in bundle.items()
                            if key not in {"runs", "values"}},
            }
            args.output.write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
            print(json.dumps(result, indent=2, default=str))
            return 1
        result = summarize(bundle)
        args.output.write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
        print(json.dumps(result, indent=2, default=str))
        return 0
    except Exception as exc:
        result = {
            "status": "FAIL",
            "source_id": SOURCE_ID,
            "source_url": SOURCE_URL,
            "error_type": type(exc).__name__,
            "error": str(exc)[:1000],
        }
        args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result, indent=2))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
