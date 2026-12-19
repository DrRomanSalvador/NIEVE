#!/usr/bin/env python3
"""Acquire and QA official CNIG/IGN MDT05 5 m terrain windows around ERHIN N002/N004."""
from __future__ import annotations

import asyncio
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import httpx
from pyproj import Transformer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.public_dem import summarize_cnig_mdt05_bytes, validate_utm30_bbox  # noqa: E402

STATION_IDS = ("N002", "N004")
HALF_WINDOW_M = 250.0
WCS_URL = "https://servicios.idee.es/wcs-inspire/mdt"
COVERAGE_ID = "Elevacion25830_5"


async def _get_with_retry(client: httpx.AsyncClient, params: list[tuple[str, str]]) -> tuple[httpx.Response, int]:
    last_response = None
    for attempt in range(4):
        response = await client.get(WCS_URL, params=params)
        if response.status_code not in {429, 500, 502, 503, 504}:
            return response, attempt + 1
        last_response = response
        if attempt < 3:
            retry_after = response.headers.get("Retry-After")
            try:
                delay = min(max(float(retry_after), 1.0), 30.0) if retry_after else 2.0 ** (attempt + 1)
            except ValueError:
                delay = 2.0 ** (attempt + 1)
            await asyncio.sleep(delay)
    return last_response, 4


async def main_async() -> dict:
    station_data = json.loads(
        (ROOT / "data/erhin_published_annual_accumulation_2008_2013.json").read_text(encoding="utf-8")
    )
    transformer = Transformer.from_crs("EPSG:4326", "EPSG:25830", always_xy=True)
    report = {
        "status": "PENDING",
        "source": "CNIG / IGN / Sistema Cartográfico Nacional MDT05-cob1",
        "source_url": WCS_URL,
        "coverage_id": COVERAGE_ID,
        "license": "CC-BY-4.0",
        "attribution": "MDT05-cob1 2008-2015 CC-BY 4.0 scne.es",
        "data_class": "BARE_EARTH_TERRAIN_ELEVATION",
        "not_snow_surface_or_snow_depth": True,
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "window_half_width_m": HALF_WINDOW_M,
        "acquisition_method": "WCS 2.0.1 GetCoverage image/tiff; raw GeoTIFF archived after CRS, native-resolution, finite-pixel and spatial-coverage QA",
        "results": [],
    }
    output_dir = ROOT / "artifacts"
    output_dir.mkdir(parents=True, exist_ok=True)
    timeout = httpx.Timeout(45.0, connect=10.0)
    async with httpx.AsyncClient(
        timeout=timeout,
        follow_redirects=True,
        headers={"User-Agent": "NivoFusion-Pyrenees-public-source-audit/1.0"},
    ) as client:
        for station in station_data["stations"]:
            if station["id"] not in STATION_IDS:
                continue
            x, y = transformer.transform(float(station["lon"]), float(station["lat"]))
            bbox = validate_utm30_bbox(
                x - HALF_WINDOW_M, y - HALF_WINDOW_M,
                x + HALF_WINDOW_M, y + HALF_WINDOW_M,
            )
            params = [
                ("SERVICE", "WCS"), ("VERSION", "2.0.1"), ("REQUEST", "GetCoverage"),
                ("COVERAGEID", COVERAGE_ID), ("FORMAT", "image/tiff"), ("CRS", "EPSG:25830"),
                ("SUBSET", f"x({bbox[0]:.2f},{bbox[2]:.2f})"),
                ("SUBSET", f"y({bbox[1]:.2f},{bbox[3]:.2f})"),
            ]
            item = {
                "station_id": station["id"],
                "station_name": station["name"],
                "station_coordinates_wgs84": {"latitude": station["lat"], "longitude": station["lon"]},
                "station_elevation_m": station["elevation_m"],
                "bbox_utm30": list(bbox),
            }
            try:
                response, attempts = await _get_with_retry(client, params)
                item["request_attempts"] = attempts
                item["http_status"] = response.status_code
                response.raise_for_status()
                content_type = response.headers.get("content-type", "").casefold()
                if "image/tiff" not in content_type:
                    raise ValueError(f"CNIG WCS did not return image/tiff: {content_type}")
                summary = summarize_cnig_mdt05_bytes(response.content, bbox)
                if summary.get("status") != "AVAILABLE":
                    raise ValueError("CNIG raster QA did not return AVAILABLE")
                filename = f"cnig-mdt05-{station['id']}.tif"
                raster_path = output_dir / filename
                raster_path.write_bytes(response.content)
                summary.update({
                    "http_status": response.status_code,
                    "content_type": content_type,
                    "raw_raster_file": f"artifacts/{filename}",
                    "raw_raster_bytes": len(response.content),
                    "raw_raster_sha256": hashlib.sha256(response.content).hexdigest(),
                    "served_from_cache": False,
                })
                item["terrain_result"] = summary
            except (httpx.HTTPError, ValueError, RuntimeError) as exc:
                item["terrain_result"] = {
                    "status": "UNAVAILABLE",
                    "source_id": "CNIG_MDT05",
                    "source_url": WCS_URL,
                    "coverage_id": COVERAGE_ID,
                    "requested_bbox_utm30": list(bbox),
                    "served_from_cache": False,
                    "error_code": type(exc).__name__,
                    "notice": "CNIG public WCS request or raster QA failed; no terrain values were synthesized.",
                }
            report["results"].append(item)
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
        "The WCS responses may omit an explicit NoData tag; in that case only finite raster pixels are counted as valid and no zero-fill or interpolation is applied.",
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
            "raw_raster_sha256": item["terrain_result"].get("raw_raster_sha256"),
        } for item in report["results"]],
        "output": str(output),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
