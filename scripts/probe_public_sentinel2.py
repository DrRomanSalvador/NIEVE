#!/usr/bin/env python3
"""Read-only live Sentinel-2 public COG probe for Formigal/Panticosa."""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.public_sentinel2 import fetch_public_sentinel2_snow_cover


async def run():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="artifacts/sentinel2-live-probe.json")
    parser.add_argument("--start-date", default="2026-03-01T00:00:00Z")
    parser.add_argument("--end-date", default="2026-05-29T23:59:59Z")
    args = parser.parse_args()
    result = await fetch_public_sentinel2_snow_cover(
        -0.40, 42.74, -0.32, 42.80,
        start_date=args.start_date, end_date=args.end_date,
        cloud_cover_max=80.0,
    )
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "status": result.get("status"),
        "source_id": result.get("source_id"),
        "item_id": result.get("item_id"),
        "acquired_at_utc": result.get("acquired_at_utc"),
        "cloud_cover_percent": result.get("cloud_cover_percent"),
        "valid_land_pixels": result.get("valid_land_pixels"),
        "ndsi_snow_fraction": (result.get("ndsi_screening") or {}).get("fractional_snow_cover"),
        "scl_snow_fraction": (result.get("scl_product_classification") or {}).get("snow_ice_fraction"),
        "window_sha256": result.get("window_sha256"),
        "output": str(output),
    }, ensure_ascii=False))
    if result.get("status") != "AVAILABLE":
        raise SystemExit(2)


if __name__ == "__main__":
    asyncio.run(run())
