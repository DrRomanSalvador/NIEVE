#!/usr/bin/env python3
"""Read-only ECMWF IFS/AIFS three-distinct-cycle live probe."""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import math
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.ecmwf_open_data import SOURCE_ID, SOURCE_URL, fetch_ecmwf_open_data


async def run():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("artifacts/ecmwf-three-cycle-probe.json"))
    parser.add_argument("--raw-dir", type=Path, default=Path("artifacts/raw-grib-three-cycles"))
    args = parser.parse_args()
    bundles = []
    for lag in (0, 6, 24):
        bundle = await fetch_ecmwf_open_data(
            42.77, -0.36, cycle_lag_hours=lag, probe_only=True, raw_archive_dir=args.raw_dir,
        )
        if bundle.get("status") != "AVAILABLE" or bundle.get("persistable") is not False or bundle.get("probe_only") is not True:
            raise RuntimeError(f"ecmwf_three_cycle_bundle_failed:{lag}:{bundle.get('status')}")
        cycle = bundle["run_issued_at_utc"]
        if any(run.get("run_issued_at_utc") != cycle for run in bundle["runs"]):
            raise RuntimeError("ecmwf_three_cycle_mixed_product_cycles")
        summaries = []
        for run in bundle["runs"]:
            values = run["values"]
            if not all(
                isinstance(row.get("value"), (int, float))
                and not isinstance(row.get("value"), bool)
                and math.isfinite(float(row["value"]))
                for row in values
            ):
                raise RuntimeError("ecmwf_three_cycle_non_finite_values")
            raw_name = run.get("raw_archive_file")
            raw_path = args.raw_dir / raw_name if raw_name else None
            if raw_path is None or not raw_path.is_file():
                raise RuntimeError("ecmwf_three_cycle_raw_archive_missing")
            if raw_path.stat().st_size != run["raw_bytes"]:
                raise RuntimeError("ecmwf_three_cycle_raw_archive_size_mismatch")
            hasher = hashlib.sha256()
            with raw_path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    hasher.update(chunk)
            digest = hasher.hexdigest()
            if digest != run["raw_sha256"]:
                raise RuntimeError("ecmwf_three_cycle_raw_archive_sha_mismatch")
            summaries.append({
                "model_id": run["model_id"],
                "stream": run["stream"],
                "product_type": run["product_type"],
                "value_count": len(values),
                "member_count": len({row["member_id"] for row in values}),
                "parameters": sorted({row["parameter"] for row in values}),
                "raw_archive_file": raw_name,
                "raw_bytes": run["raw_bytes"],
                "raw_sha256": run["raw_sha256"],
            })
        bundles.append({
            "cycle_lag_hours": lag,
            "run_issued_at_utc": cycle,
            "latest_cycles_utc": bundle["latest_cycles_utc"],
            "run_age_hours": bundle["run_age_hours"],
            "transport_mirror": bundle["transport_mirror"],
            "runs": summaries,
        })
    cycles = sorted(datetime.fromisoformat(item["run_issued_at_utc"]) for item in bundles)
    distinct = len({item.isoformat() for item in cycles}) == 3
    spacing = [(cycles[i+1]-cycles[i]).total_seconds()/3600 for i in range(2)]
    # The selected runs are intentionally 14 Dec 12Z, 15 Dec 06Z, and 15 Dec 12Z.
    # Chronological gaps are therefore 18h then 6h; compare the gap set so ordering
    # cannot create a false failure while retaining the exact expected intervals.
    if not distinct or sorted(spacing) != [6.0, 18.0]:
        raise RuntimeError(f"ecmwf_three_cycle_spacing_invalid:{spacing}")
    result = {
        "status": "THREE_DISTINCT_CYCLE_BUNDLE_PASS",
        "source_id": SOURCE_ID,
        "source_url": SOURCE_URL,
        "probe_count": len(bundles),
        "distinct_cycle_count": len({item.isoformat() for item in cycles}),
        "cycle_spacing_hours": spacing,
        "bundles": bundles,
        "notice": "Three complete same-cycle IFS/AIFS/50-member IFS-ENS bundles; technical source stability only, not forecast-skill validation.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": result["status"],
        "distinct_cycle_count": result["distinct_cycle_count"],
        "cycles_utc": [item.isoformat() for item in cycles],
        "cycle_spacing_hours": spacing,
        "total_raw_files": sum(len(item["runs"]) for item in bundles),
        "output": str(args.output),
    }, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(run())
