#!/usr/bin/env python3
"""Read-only CNIG/IGN MDT05 5 m terrain sample around ERHIN N002/N004 points."""
from __future__ import annotations

import asyncio
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from pyproj import Transformer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.public_dem import fetch_cnig_mdt05  # noqa: E402

STATION_IDS = ("N002", "N004")
HALF_WINDOW_M = 250.0


async def main_async() -> dict:
    station_data = json.loads(
        (ROOT / "data/erhin_published_annual_accumulation_2008_2013.json").read_text(encoding="utf-8")
    )
    transformer = Transformer.from_crs("EPSG:4326", "EPSG:25830", always_xy=True)
    report = {
        "status": "PENDING",
        "source": "CNIG / IGN / Sistema Cartográfico Nacional MDT05-cob1",
        "source_url": "https://servicios.idee.es/wcs-inspire/mdt",
        "coverage_id": "Elevacion25830_5",
        "license": "CC-BY-4.0",
        "attribution": "MDT05-cob1 2008-2015 CC-BY 4.0 scne.es",
        "data_class": "BARE_EARTH_TERRAIN_ELEVATION",
        "not_snow_surface_or_snow_depth": True,
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "window_half_width_m": HALF_WINDOW_M,
        "results": [],
    }
    for station in station_data["stations"]:
        if station["id"] not in STATION_IDS:
            continue
        x, y = transformer.transform(float(station["lon"]), float(station["lat"]))
        bbox = (x-HALF_WINDOW_M, y-HALF_WINDOW_M, x+HALF_WINDOW_M, y+HALF_WINDOW_M)
        result = await fetch_cnig_mdt05(*bbox, force_refresh=True)
        report["results"].append({
            "station_id": station["id"],
            "station_name": station["name"],
            "station_coordinates_wgs84": {"latitude": station["lat"], "longitude": station["lon"]},
            "station_elevation_m": station["elevation_m"],
            "bbox_utm30": list(bbox),
            "terrain_result": result,
        })
    available = sum(item["terrain_result"].get("status") == "AVAILABLE" for item in report["results"])
    report["available_window_count"] = available
    report["status"] = "CNIG_MDT05_REAL_RASTER_WINDOWS_ACQUIRED" if available == len(report["results"]) and available else (
        "PARTIAL_CNIG_MDT05_RASTER_ACQUISITION" if available else "CNIG_MDT05_UNAVAILABLE"
    )
    report["limitations"] = [
        "MDT05 is a 2008-2015 bare-earth terrain model, not a current snow surface.",
        "The two 500 m windows are station-centred samples, not full resort or per-piste coverage.",
        "Derived slope/aspect are terrain derivatives from the native 5 m raster; no snow state is inferred.",
        "ERHIN station coordinates are reference points; this probe does not establish a field-report station-code crosswalk.",
    ]
    return report


def main() -> int:
    report = asyncio.run(main_async())
    output = ROOT / "artifacts/cnig-mdt05-terrain-probe.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": report["status"],
        "available_window_count": report["available_window_count"],
        "results": [{
            "station_id": item["station_id"],
            "status": item["terrain_result"].get("status"),
            "elevation": item["terrain_result"].get("elevation_m"),
            "terrain_features": item["terrain_result"].get("terrain_features"),
        } for item in report["results"]],
        "output": str(output),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
