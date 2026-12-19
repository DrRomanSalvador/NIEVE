#!/usr/bin/env python3
"""Read-only WCS response-format diagnostic for the official CNIG MDT05 service."""
from __future__ import annotations

import asyncio
import hashlib
import json
from datetime import datetime, timezone
from email import policy
from email.parser import BytesParser
from pathlib import Path

import rasterio
from rasterio.io import MemoryFile

import httpx
from pyproj import Transformer

URL = "https://servicios.idee.es/wcs-inspire/mdt"
COVERAGE = "Elevacion25830_5"
OUT = Path("artifacts/cnig-wcs-format-diagnostic.json")


async def main() -> int:
    transformer = Transformer.from_crs("EPSG:4326", "EPSG:25830", always_xy=True)
    x, y = transformer.transform(-0.43, 42.75)
    half = 250.0
    base = [
        ("SERVICE", "WCS"), ("VERSION", "2.0.1"), ("REQUEST", "GetCoverage"),
        ("COVERAGEID", COVERAGE), ("CRS", "EPSG:25830"),
        ("SUBSET", f"x({x-half:.2f},{x+half:.2f})"),
        ("SUBSET", f"y({y-half:.2f},{y+half:.2f})"),
    ]
    variants = [
        ("geotiff_direct", [("FORMAT", "image/tiff")]),
        ("geotiff_multipart", [("FORMAT", "image/tiff"), ("MEDIATYPE", "multipart/related")]),
        ("geotiff_alias", [("FORMAT", "image/geotiff")]),
        ("ascii_grid", [("FORMAT", "application/asc")]),
        ("png_control", [("FORMAT", "image/png")]),
    ]
    report = {
        "source": URL, "coverage_id": COVERAGE, "crs": "EPSG:25830",
        "station": {"id": "N002", "latitude": 42.75, "longitude": -0.43},
        "bbox_utm30": [x-half, y-half, x+half, y+half],
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "variants": [],
    }
    timeout = httpx.Timeout(45.0, connect=10.0)
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True,
        headers={"User-Agent": "NivoFusion-Pyrenees-public-source-audit/1.0"}) as client:
        for name, extra in variants:
            item = {"variant": name}
            try:
                response = await client.get(URL, params=base + extra)
                content = response.content
                item.update({
                    "http_status": response.status_code,
                    "content_type": response.headers.get("content-type"),
                    "content_length": len(content),
                    "sha256": hashlib.sha256(content).hexdigest(),
                    "prefix_hex": content[:32].hex(),
                    "prefix_text": content[:240].decode("utf-8", "replace"),
                })
                raster_bytes = content
                if "multipart/" in (response.headers.get("content-type") or "").lower():
                    message = BytesParser(policy=policy.default).parsebytes(
                        b"Content-Type: " + response.headers.get("content-type", "").encode()
                        + b"\r\nMIME-Version: 1.0\r\n\r\n" + content
                    )
                    parts = list(message.iter_parts())
                    item["mime_parts"] = [{
                        "content_type": part.get_content_type(),
                        "content_length": len(part.get_payload(decode=True) or b""),
                        "filename": part.get_filename(),
                    } for part in parts]
                    for part in parts:
                        filename = (part.get_filename() or "").lower()
                        payload_bytes = part.get_payload(decode=True) or b""
                        if filename.endswith(".asc"):
                            item["ascii_grid_header"] = payload_bytes[:600].decode("ascii", "replace")
                            Path("artifacts/cnig-wcs.asc").write_bytes(payload_bytes)
                        elif filename.endswith(".prj"):
                            item["projection_wkt"] = payload_bytes.decode("utf-8", "replace")
                        elif filename.endswith(".aux.xml"):
                            item["auxiliary_metadata"] = payload_bytes.decode("utf-8", "replace")[:2000]
                    raster_part = next((part for part in parts if part.get_content_type() in
                                        {"image/tiff", "application/octet-stream"} and
                                        (part.get_filename() or "").lower().endswith((".tif", ".tiff"))), None)
                    if raster_part is not None:
                        raster_bytes = raster_part.get_payload(decode=True) or b""
                if name.startswith("geotiff") and raster_bytes:
                    raster_path = Path("artifacts") / f"cnig-{name}.tif"
                    raster_path.parent.mkdir(parents=True, exist_ok=True)
                    raster_path.write_bytes(raster_bytes)
                    with MemoryFile(raster_bytes) as memory_file:
                        with memory_file.open() as dataset:
                            item["raster_qa"] = {
                                "readable": True,
                                "driver": dataset.driver,
                                "width": dataset.width,
                                "height": dataset.height,
                                "count": dataset.count,
                                "crs": dataset.crs.to_string() if dataset.crs else None,
                                "crs_epsg": dataset.crs.to_epsg() if dataset.crs else None,
                                "transform": list(dataset.transform),
                                "nodata": dataset.nodata,
                                "dtype": list(dataset.dtypes),
                                "bounds": list(dataset.bounds),
                                "tags": dataset.tags(),
                                "band_min": float(dataset.read(1).min()),
                                "band_max": float(dataset.read(1).max()),
                                "band_unique_count": int(len(set(dataset.read(1).ravel().tolist()))),
                                "sample_values": dataset.read(1)[::25, ::25].tolist(),
                            }
                    item["raster_file"] = str(raster_path)
            except Exception as exc:
                item["error_type"] = type(exc).__name__
                item["error_detail"] = str(exc)[:240]
            report["variants"].append(item)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"variants": [{
        "variant": x["variant"], "http_status": x.get("http_status"),
        "content_type": x.get("content_type"), "content_length": x.get("content_length"),
        "error_type": x.get("error_type")
    } for x in report["variants"]]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
