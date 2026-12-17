#!/usr/bin/env python3
"""Read-only three-window Sentinel-2 public COG probe for Formigal."""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.public_sentinel2 import fetch_public_sentinel2_snow_cover

WINDOWS = (
    ("2026-03-01T00:00:00Z", "2026-03-31T23:59:59Z"),
    ("2026-04-01T00:00:00Z", "2026-04-30T23:59:59Z"),
    ("2026-05-01T00:00:00Z", "2026-05-29T23:59:59Z"),
)


async def run():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="artifacts/sentinel2-live-probes.json")
    args = parser.parse_args()
    probes = []
    for start_date, end_date in WINDOWS:
        result = await fetch_public_sentinel2_snow_cover(
            -0.40, 42.74, -0.32, 42.80,
            start_date=start_date, end_date=end_date,
            cloud_cover_max=80.0,
        )
        probes.append(result)
    item_ids = [item.get("item_id") for item in probes if item.get("status") == "AVAILABLE"]
    distinct = len(item_ids) == len(set(item_ids))
    report = {
        "source_id": "EARTH_SEARCH_SENTINEL2_C1_L2A",
        "probe_count": len(probes),
        "available_count": sum(item.get("status") == "AVAILABLE" for item in probes),
        "distinct_scene_count": len(set(item_ids)),
        "distinct_scenes": distinct,
        "probes": probes,
    }
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "probe_count": report["probe_count"],
        "available_count": report["available_count"],
        "distinct_scene_count": report["distinct_scene_count"],
        "distinct_scenes": distinct,
        "scenes": [{
            "status": item.get("status"),
            "item_id": item.get("item_id"),
            "acquired_at_utc": item.get("acquired_at_utc"),
            "tile_id": item.get("tile_id"),
            "valid_land_fraction": item.get("valid_land_fraction"),
            "selection_policy": item.get("selection_policy"),
            "cloud_cover_percent": item.get("cloud_cover_percent"),
            "valid_land_pixels": item.get("valid_land_pixels"),
            "ndsi_snow_fraction": (item.get("ndsi_screening") or {}).get("fractional_snow_cover"),
            "scl_snow_fraction": (item.get("scl_product_classification") or {}).get("snow_ice_fraction"),
            "window_sha256": item.get("window_sha256"),
        } for item in probes],
        "output": str(output),
    }, ensure_ascii=False))
    if report["available_count"] != 3 or not distinct:
        raise SystemExit(2)


if __name__ == "__main__":
    asyncio.run(run())
