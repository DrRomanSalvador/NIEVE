#!/usr/bin/env python3
"""Download and inspect the Copernicus DEM GLO-30 tile covering the reference AOI."""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import rasterio
import requests
import yaml

ROOT = Path(__file__).resolve().parents[1]
LAT, LON = 42.77, -0.36
SOUTH, WEST, NORTH, EAST = [float(v) for v in os.getenv("OSM_BBOX", "42.64,-0.48,42.84,-0.20").split(",")]
TILE = "Copernicus_DSM_COG_10_N42_00_W001_00_DEM"
URL = f"https://copernicus-dem-30m.s3.eu-central-1.amazonaws.com/{TILE}/{TILE}.tif"
TARGET = ROOT / "data" / "dem" / f"{TILE}.tif"
MANIFEST = ROOT / "data" / "MANIFEST.yaml"


def main() -> int:
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    response = requests.get(URL, stream=True, timeout=(30, 240))
    response.raise_for_status()
    digest = hashlib.sha256()
    size = 0
    with TARGET.open("wb") as handle:
        for chunk in response.iter_content(chunk_size=1024 * 1024):
            if chunk:
                handle.write(chunk)
                digest.update(chunk)
                size += len(chunk)
    with rasterio.open(TARGET) as raster:
        bounds = raster.bounds
        crs = raster.crs.to_string() if raster.crs else None
        transform = raster.transform
        resolution = [abs(transform.a), abs(transform.e)]
        point_covered = bounds.left <= LON <= bounds.right and bounds.bottom <= LAT <= bounds.top
        aoi_covered = (
            bounds.left <= WEST and bounds.right >= EAST
            and bounds.bottom <= SOUTH and bounds.top >= NORTH
        )
        report = {
            "dataset_id": "copernicus_dem_glo30",
            "url": URL,
            "downloaded_at": datetime.now(timezone.utc).isoformat(),
            "bytes": size,
            "sha256": digest.hexdigest(),
            "crs": crs,
            "bounds": [bounds.left, bounds.bottom, bounds.right, bounds.top],
            "resolution_degrees": resolution,
            "width": raster.width,
            "height": raster.height,
            "nodata": raster.nodata,
            "reference_point_covered": point_covered,
            "provisional_bbox_covered": aoi_covered,
            "data_type": "digital_surface_model",
            "status": "DESCARGADA",
            "reason": "Raster and checksum downloaded; CRS and provisional AOI inspected. No official resort polygon or validated piste geometries exist, so coverage is insufficient for VERIFICADA.",
        }
    if not point_covered or not aoi_covered or crs is None:
        report["status"] = "RECHAZADA"
        report["reason"] = "Raster does not cover the reference point and provisional bbox, or CRS metadata is absent."
    manifest = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))
    entry = next(item for item in manifest["datasets"] if item["dataset_id"] == report["dataset_id"])
    entry.update({
        "url": URL, "license": "Copernicus DEM GLO-30 Public licence; see official Copernicus DEM terms",
        "attribution": "Copernicus DEM / European Union",
        "downloaded_at": report["downloaded_at"], "valid_at": None,
        "sha256": report["sha256"], "crs": crs,
        "spatial_resolution": resolution, "coverage": report["bounds"],
        "status": report["status"], "reason": report["reason"],
        "file": str(TARGET.relative_to(ROOT)), "bytes": size,
        "reference_point_covered": point_covered, "provisional_bbox_covered": aoi_covered,
        "data_type": "digital_surface_model",
    })
    MANIFEST.write_text(yaml.safe_dump(manifest, sort_keys=False, allow_unicode=True), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "DESCARGADA" else 1


if __name__ == "__main__":
    raise SystemExit(main())
