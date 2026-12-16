#!/usr/bin/env python3
"""Read-only ICEARAGON/IGEAR WCS terrain coverage discovery and sample probe."""
from __future__ import annotations

import hashlib
import json
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

import requests
from pyproj import Transformer

WCS_URL = "https://icearagon.aragon.es/arcgis/services/AragonReferencia/mde/MapServer/WCSServer"
CAPABILITIES_PARAMS = {"service": "WCS", "request": "GetCapabilities", "version": "1.0.0"}
HALF_WINDOW_M = 250.0


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def parse_coverages(xml_bytes: bytes) -> list[dict]:
    root = ET.fromstring(xml_bytes)
    coverages = []
    for element in root.iter():
        if _local_name(element.tag) != "coverageofferingbrief":
            continue
        values = {}
        for child in list(element):
            values[_local_name(child.tag)] = (child.text or "").strip()
        name = values.get("name")
        if name:
            coverages.append({"name": name, "label": values.get("label") or values.get("description")})
    return coverages


def _inspect_geotiff(content: bytes) -> dict:
    import numpy as np
    import rasterio
    from rasterio.io import MemoryFile

    with MemoryFile(content) as memory:
        with memory.open() as dataset:
            values = dataset.read(1, masked=True)
            valid = values.compressed()
            return {
                "status": "GEOTIFF_READ",
                "content_sha256": hashlib.sha256(content).hexdigest(),
                "content_bytes": len(content),
                "crs": str(dataset.crs) if dataset.crs else None,
                "width": dataset.width,
                "height": dataset.height,
                "count": dataset.count,
                "dtype": dataset.dtypes[0],
                "nodata": dataset.nodata,
                "transform": list(dataset.transform),
                "resolution": list(dataset.res),
                "band_description": dataset.descriptions[0],
                "band_tags": dataset.tags(1),
                "valid_pixel_count": int(valid.size),
                "min": float(np.min(valid)) if valid.size else None,
                "median": float(np.median(valid)) if valid.size else None,
                "max": float(np.max(valid)) if valid.size else None,
            }


def main() -> int:
    output = Path("artifacts/igear-wcs-terrain-probe.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    report = {
        "status": "UNAVAILABLE",
        "source": "ICEARAGON / Instituto Geográfico de Aragón WCS",
        "wcs_url": WCS_URL,
        "documented_products": ["MDT 5 m", "MDT 20 m", "orientation 20 m", "slope 20 m"],
        "documented_wcs_version": "1.0.0",
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "license_status": "TERMS_NOT_CAPTURED; do not assume commercial redistribution rights",
        "data_class": "OFFICIAL_REGIONAL_TERRAIN_COVERAGE",
        "results": [],
    }
    try:
        response = requests.get(WCS_URL, params=CAPABILITIES_PARAMS, timeout=60)
        report["capabilities_http_status"] = response.status_code
        response.raise_for_status()
        report["capabilities_sha256"] = hashlib.sha256(response.content).hexdigest()
        coverages = parse_coverages(response.content)
        report["coverage_count"] = len(coverages)
        report["coverages"] = coverages
        if not coverages:
            report["status"] = "CAPABILITIES_RETRIEVED_NO_COVERAGES_PARSED"
        else:
            report["status"] = "CAPABILITIES_RETRIEVED"
            station_data = json.loads(Path("data/erhin_published_annual_accumulation_2008_2013.json").read_text(encoding="utf-8"))
            transformer = Transformer.from_crs("EPSG:4326", "EPSG:25830", always_xy=True)
            candidate_coverages = [
                item for item in coverages
                if any(token in (item["name"] + " " + str(item.get("label") or "")).lower()
                       for token in ("mdt", "elev", "pend", "slope", "orient", "aspect"))
            ]
            report["candidate_terrain_coverages"] = candidate_coverages
            for station in station_data["stations"]:
                if station["id"] not in {"N002", "N004"}:
                    continue
                x, y = transformer.transform(float(station["lon"]), float(station["lat"]))
                bbox = (x-HALF_WINDOW_M, y-HALF_WINDOW_M, x+HALF_WINDOW_M, y+HALF_WINDOW_M)
                for coverage in candidate_coverages:
                    coverage_text = (coverage["name"] + " " + str(coverage.get("label") or "")).lower()
                    native_resolution_m = 5 if re.search(r"mdt0?5|5\\s*m|5m", coverage_text) else (
                        20 if re.search(r"mdt20|20\\s*m|20m", coverage_text) else None
                    )
                    requested_width = int((2 * HALF_WINDOW_M) / native_resolution_m) if native_resolution_m else 25
                    params = {
                        "service": "WCS",
                        "version": "1.0.0",
                        "request": "GetCoverage",
                        "coverage": coverage["name"],
                        "crs": "EPSG:25830",
                        "bbox": ",".join(str(round(value, 3)) for value in bbox),
                        "width": requested_width,
                        "height": requested_width,
                        "format": "GeoTIFF",
                    }
                    item = {
                        "station_id": station["id"],
                        "coverage": coverage,
                        "native_resolution_m": native_resolution_m,
                        "requested_width": requested_width,
                        "bbox_utm30": list(bbox),
                    }
                    try:
                        sample = requests.get(WCS_URL, params=params, timeout=90)
                        item["http_status"] = sample.status_code
                        item["content_type"] = sample.headers.get("content-type")
                        sample.raise_for_status()
                        if sample.content[:4] in (b"II*\x00", b"MM\x00*"):
                            item.update(_inspect_geotiff(sample.content))
                        else:
                            item["status"] = "NON_GEOTIFF_RESPONSE"
                            item["response_excerpt"] = sample.text[:500]
                    except requests.RequestException as exc:
                        item["status"] = "GETCOVERAGE_FAILED"
                        item["error_type"] = type(exc).__name__
                        if getattr(exc, "response", None) is not None:
                            item["http_error_status"] = exc.response.status_code
                    except Exception as exc:
                        item["status"] = "RASTER_INSPECTION_FAILED"
                        item["error_type"] = type(exc).__name__
                        item["detail"] = str(exc)[:300]
                    report["results"].append(item)
            raster_count = sum(item.get("status") == "GEOTIFF_READ" for item in report["results"])
            report["geotiff_sample_count"] = raster_count
            if raster_count:
                report["status"] = "IGEAR_TERRAIN_RASTERS_ACQUIRED"
    except (requests.RequestException, ET.ParseError) as exc:
        report["status"] = "CAPABILITIES_REQUEST_FAILED"
        report["error_type"] = type(exc).__name__
        report["detail"] = str(exc)[:500]
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": report["status"],
        "coverage_count": report.get("coverage_count"),
        "candidate_terrain_coverages": report.get("candidate_terrain_coverages"),
        "geotiff_sample_count": report.get("geotiff_sample_count", 0),
        "results": [{
            "station_id": item["station_id"],
            "coverage": item["coverage"]["name"],
            "status": item.get("status"),
            "resolution": item.get("resolution"),
            "valid_pixel_count": item.get("valid_pixel_count"),
        } for item in report["results"]],
        "output": str(output),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
