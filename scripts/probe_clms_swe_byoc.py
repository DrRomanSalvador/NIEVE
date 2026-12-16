#!/usr/bin/env python3
"""Authenticated sample acquisition of CLMS Northern Hemisphere SWE v2 BYOC data.

The product is a 5 km satellite-derived SWE estimate. It is not in-situ ground
truth and is not admitted as independent validation of the snowpack predictor.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import requests

TOKEN_URL = "https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token"
PROCESS_URL = "https://sh.dataspace.copernicus.eu/process/v1"
COLLECTION_ID = "f38bc9f2-5a14-448f-8265-b8070fe288bb"
PRODUCT_DOI = "10.2909/9029c361-18b7-4189-bff9-744a2821858d"
DATES = ("2025-03-25", "2026-05-06")
EVALSCRIPT = """//VERSION=3
function setup() {
  return {
    input: ["SWE", "VAR", "dataMask"],
    output: { bands: 3, sampleType: "FLOAT32" }
  };
}
function evaluatePixel(sample) {
  return [sample.SWE, sample.VAR, sample.dataMask];
}
"""


def inspect_geotiff(payload: bytes) -> dict:
    import numpy as np
    import rasterio
    from rasterio.io import MemoryFile

    with MemoryFile(payload) as memory_file:
        with memory_file.open() as dataset:
            values = dataset.read()
            swe = values[0].astype("float64")
            variance = values[1].astype("float64")
            mask = values[2] > 0.5
            valid = swe[mask & np.isfinite(swe)]
            valid_variance = variance[mask & np.isfinite(variance)]
            return {
                "width": dataset.width,
                "height": dataset.height,
                "count": dataset.count,
                "crs": str(dataset.crs) if dataset.crs else None,
                "transform": list(dataset.transform),
                "bounds": list(dataset.bounds),
                "dtypes": list(dataset.dtypes),
                "nodata": dataset.nodata,
                "valid_pixel_count": int(valid.size),
                "pixel_count": int(dataset.width * dataset.height),
                "swe_mm_min": float(valid.min()) if valid.size else None,
                "swe_mm_max": float(valid.max()) if valid.size else None,
                "swe_mm_values": [float(x) for x in valid.tolist()],
                "variance_mm2_min": float(valid_variance.min()) if valid_variance.size else None,
                "variance_mm2_max": float(valid_variance.max()) if valid_variance.size else None,
                "variance_mm2_values": [float(x) for x in valid_variance.tolist()],
            }


def main() -> int:
    missing = [key for key in ("CDSE_USERNAME", "CDSE_PASSWORD") if not os.getenv(key)]
    output_dir = Path("data/cdse/swe")
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = Path("data/cdse/swe_probe.json")
    if missing:
        report = {
            "status": "NOT_CONFIGURED",
            "missing_secrets": missing,
            "source": "Copernicus Land Monitoring Service SWE 2024-present v2",
            "collection_id": COLLECTION_ID,
            "product_doi": PRODUCT_DOI,
            "notice": "No authenticated download attempted. The product is a 5 km satellite-derived SWE estimate, not field ground truth.",
        }
        output_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report, ensure_ascii=False))
        return 0

    session = requests.Session()
    token_response = session.post(TOKEN_URL, data={
        "client_id": "cdse-public",
        "grant_type": "password",
        "username": os.environ["CDSE_USERNAME"],
        "password": os.environ["CDSE_PASSWORD"],
    }, timeout=45)
    token_response.raise_for_status()
    session.headers["Authorization"] = f"Bearer {token_response.json()['access_token']}"
    station_data = json.loads(Path("data/erhin_published_annual_accumulation_2008_2013.json").read_text(encoding="utf-8"))
    stations = [item for item in station_data["stations"] if item["id"] in {"N003", "N004"}]
    results = []
    for station in stations:
        lon, lat = float(station["lon"]), float(station["lat"])
        bbox = [lon - 0.025, lat - 0.025, lon + 0.025, lat + 0.025]
        for day in DATES:
            request_body = {
                "input": {
                    "bounds": {"bbox": bbox},
                    "data": [{
                        "type": f"byoc-{COLLECTION_ID}",
                        "dataFilter": {
                            "timeRange": {
                                "from": f"{day}T00:00:00Z",
                                "to": f"{day}T23:59:59Z",
                            }
                        },
                    }],
                },
                "output": {
                    "width": 1,
                    "height": 1,
                    "responses": [{
                        "identifier": "default",
                        "format": {"type": "image/tiff"},
                    }],
                },
                "evalscript": EVALSCRIPT,
            }
            item = {
                "station_id": station["id"],
                "station_name": station["name"],
                "station_coordinates": {"longitude": lon, "latitude": lat, "elevation_m": station["elevation_m"]},
                "date": day,
                "bbox_wgs84": bbox,
                "spatial_support": "single 5 km raster sample request around station coordinate; not a station observation",
            }
            try:
                response = session.post(PROCESS_URL, json=request_body, headers={"Accept": "image/tiff"}, timeout=120)
                item["http_status"] = response.status_code
                item["content_type"] = response.headers.get("content-type")
                response.raise_for_status()
                if not response.content.startswith((b"II*\x00", b"MM\x00*")):
                    item["status"] = "NON_TIFF_RESPONSE"
                    item["response_excerpt"] = response.text[:500]
                else:
                    safe_name = f"{station['id']}_{day}.tif"
                    target = output_dir / safe_name
                    target.write_bytes(response.content)
                    item["path"] = str(target)
                    item["bytes"] = len(response.content)
                    item["sha256"] = hashlib.sha256(response.content).hexdigest()
                    item["raster"] = inspect_geotiff(response.content)
                    item["status"] = "VALID_PIXEL_AVAILABLE" if item["raster"]["valid_pixel_count"] else "NO_VALID_PIXEL"
            except requests.RequestException as exc:
                item["status"] = "REQUEST_FAILED"
                item["error_type"] = type(exc).__name__
                if getattr(exc, "response", None) is not None:
                    item["response_excerpt"] = exc.response.text[:500]
            except Exception as exc:
                item["status"] = "RASTER_PARSE_FAILED"
                item["error_type"] = type(exc).__name__
                item["detail"] = str(exc)[:300]
            results.append(item)

    valid = sum(item.get("status") == "VALID_PIXEL_AVAILABLE" for item in results)
    report = {
        "status": "SAMPLE_ACQUISITION_COMPLETED" if valid else "NO_VALID_SAMPLES",
        "source": "Copernicus Land Monitoring Service / CDSE Sentinel Hub BYOC",
        "collection_id": COLLECTION_ID,
        "product_doi": PRODUCT_DOI,
        "source_documentation": "https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Data/clms/bio-geophysical-parameters/snow/snow-water-equivalent/swe_northernhemisphere_5km_daily_v2.html",
        "provider_description": "Daily Northern Hemisphere snow-water-equivalent product, 5 km, EPSG:4326, units mm; JRC/EEA on behalf of European Commission.",
        "reuse": "CLMS documentation states products are free of charge and may be used for any purpose; preserve dataset citation and attribution.",
        "data_class": "REMOTE_SENSING_DERIVED_SWE_GRID",
        "independent_field_ground_truth": False,
        "eligible_as_predictor_validation_target": False,
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "valid_sample_count": valid,
        "requested_sample_count": len(results),
        "results": results,
        "notice": "Never substitute this 5 km satellite-derived SWE grid for an in-situ snow-depth or SWE sensor. It may support display and cross-product diagnostics only until dependency and uncertainty analysis are complete.",
    }
    output_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": report["status"],
        "valid_sample_count": valid,
        "requested_sample_count": len(results),
        "output": str(output_path),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
