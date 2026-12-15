#!/usr/bin/env python3
"""Read-only live probe for exact ERHIN field-measurement/GIS joins."""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.erhin_field_campaigns import load_erhin_field_campaigns
from app.miteco_erhin_gis import fetch_miteco_erhin_gis_inventory, join_erhin_field_campaigns_to_gis


async def run():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("artifacts/erhin-georeferenced-field-probe.json"))
    args = parser.parse_args()
    field = load_erhin_field_campaigns()
    gis = await fetch_miteco_erhin_gis_inventory(force_refresh=True)
    joined = join_erhin_field_campaigns_to_gis(field, gis)
    report = {
        "field_campaign_source_id": field.get("source_id"),
        "gis_inventory_status": gis.get("status"),
        "gis_datasets": [{
            "dataset": item.get("dataset"),
            "feature_count": item.get("feature_count"),
            "sha256": item.get("sha256"),
            "crs": item.get("crs"),
            "status": item.get("status", "PARSED"),
        } for item in gis.get("datasets", [])],
        "join": joined,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "gis_inventory_status": gis.get("status"),
        "datasets_parsed": gis.get("datasets_parsed"),
        "matched_point_count": joined.get("matched_point_count"),
        "eligible_independent_point_validation_count": joined.get("eligible_independent_point_validation_count"),
        "unmatched_or_excluded_count": joined.get("unmatched_or_excluded_count"),
        "output": str(args.output),
    }, ensure_ascii=False))
    if gis.get("status") == "ROBOTS_UNVERIFIED":
        print("BLOCKED_ROBOTS_UNVERIFIED: no GML download was attempted.")
        return
    if joined.get("matched_point_count", 0) < 1:
        raise SystemExit(2)
    if joined.get("eligible_independent_point_validation_count", 0) < 1:
        raise SystemExit(3)


if __name__ == "__main__":
    asyncio.run(run())
