"""Public CNIG/IGN MDT05 WCS acquisition and raster QA.

The product is terrain elevation (not snow surface). It is a 5 m first-coverage
model (2008-2015), orthometric heights, EPSG:25830. No snow depth is inferred.
"""
from __future__ import annotations

import asyncio
import copy
import hashlib
import math
import time
from typing import Any

import httpx
import numpy as np

WCS_URL = "https://servicios.idee.es/wcs-inspire/mdt"
COVERAGE_ID = "Elevacion25830_5"
CRS = "EPSG:25830"
PIXEL_SIZE_M = 5.0
MAX_SIDE_M = 5000.0
MAX_PIXELS = 1_000_000
MAX_BYTES = 50 * 1024 * 1024
TIMEOUT = httpx.Timeout(30.0, connect=8.0)
ATTRIBUTION = "MDT05-cob1 2008-2015 CC-BY 4.0 scne.es"
_cache: dict[str, tuple[float, dict[str, Any]]] = {}
_lock = asyncio.Lock()


def validate_utm30_bbox(xmin: float, ymin: float, xmax: float, ymax: float) -> tuple[float, float, float, float]:
    values = (xmin, ymin, xmax, ymax)
    if not all(math.isfinite(value) for value in values):
        raise ValueError("bbox coordinates must be finite")
    if xmax <= xmin or ymax <= ymin:
        raise ValueError("bbox must have positive width and height")
    width, height = xmax - xmin, ymax - ymin
    if width > MAX_SIDE_M or height > MAX_SIDE_M:
        raise ValueError("bbox width and height must each be <= 5000 m")
    estimated_pixels = math.ceil(width / PIXEL_SIZE_M) * math.ceil(height / PIXEL_SIZE_M)
    if estimated_pixels > MAX_PIXELS:
        raise ValueError("bbox exceeds the 1,000,000 pixel processing limit")
    if not (100000 <= xmin <= 900000 and 4000000 <= ymin <= 5000000 and
            100000 <= xmax <= 900000 and 4000000 <= ymax <= 5000000):
        raise ValueError("bbox is outside the expected mainland Spain UTM zone 30 coordinate range")
    return values


def summarize_cnig_mdt05_bytes(content: bytes, bbox: tuple[float, float, float, float]) -> dict[str, Any]:
    if not content or len(content) > MAX_BYTES:
        raise ValueError("CNIG raster is empty or exceeds 50 MiB")
    try:
        import rasterio
        from rasterio.io import MemoryFile
    except ImportError as exc:
        raise RuntimeError("rasterio_required_for_cnig_mdt05") from exc
    try:
        import rasterio
        from rasterio.io import MemoryFile
    try:
        with MemoryFile(content) as mem:
            with mem.open() as dataset:
                if dataset.count != 1:
                    raise ValueError("CNIG MDT05 response must contain exactly one elevation band")
                if dataset.crs is None or dataset.crs.to_epsg() != 25830:
                    raise ValueError("CNIG MDT05 response CRS must be EPSG:25830")
                if dataset.nodata is None:
                    raise ValueError("CNIG MDT05 raster must declare NoData")
                if dataset.width * dataset.height > MAX_PIXELS:
                    raise ValueError("CNIG MDT05 raster exceeds the 1,000,000 pixel processing limit")
                res_x, res_y = abs(float(dataset.transform.a)), abs(float(dataset.transform.e))
                if not (math.isclose(res_x, PIXEL_SIZE_M, abs_tol=0.1) and
                        math.isclose(res_y, PIXEL_SIZE_M, abs_tol=0.1)):
                    raise ValueError("CNIG MDT05 response must retain 5 m native resolution")
                band = dataset.read(1, masked=True).astype("float32")
                values = np.asarray(band.filled(np.nan))
                valid = (~np.ma.getmaskarray(band)) & np.isfinite(values)
                samples = values[valid]
                if samples.size == 0:
                    raise ValueError("CNIG MDT05 raster contains no valid terrain cells")
                total = int(dataset.width * dataset.height)
                return {
                    "status": "AVAILABLE",
                    "source_id": "CNIG_MDT05",
                    "source_owner": "IGN / CNIG / Sistema Cartográfico Nacional",
                    "source_url": WCS_URL,
                    "coverage_id": COVERAGE_ID,
                    "license": "CC-BY-4.0",
                    "attribution": ATTRIBUTION,
                    "acquisition_epoch": "2008-2015",
                    "crs": CRS,
                    "vertical_datum": "orthometric; geoid model not specified in catalogue metadata",
                    "measurement_semantics": "bare_earth_terrain_elevation_not_snow_surface",
                    "elevation_unit": "m",
                    "pixel_size_m": [res_x, res_y],
                    "raster_shape": {"width": int(dataset.width), "height": int(dataset.height)},
                    "valid_pixel_count": int(samples.size),
                    "nodata_pixel_count": total - int(samples.size),
                    "elevation_m": {
                        "min": float(np.min(samples)),
                        "p10": float(np.percentile(samples, 10)),
                        "median": float(np.median(samples)),
                        "mean": float(np.mean(samples)),
                        "p90": float(np.percentile(samples, 90)),
                        "max": float(np.max(samples)),
                    },
                    "requested_bbox_utm30": list(bbox),
                    "raster_sha256": hashlib.sha256(content).hexdigest(),
                    "notice": "Terrain elevation only. It must not be interpreted as snow depth, snow surface elevation, piste condition or piste safety.",
                }
    except rasterio.errors.RasterioError as exc:
        raise ValueError("CNIG response is not a readable GeoTIFF") from exc


async def fetch_cnig_mdt05(xmin: float, ymin: float, xmax: float, ymax: float, *, force_refresh: bool = False) -> dict[str, Any]:
    bbox = validate_utm30_bbox(xmin, ymin, xmax, ymax)
    key = hashlib.sha256(",".join(f"{value:.2f}" for value in bbox).encode()).hexdigest()
    now = time.monotonic()
    cached = _cache.get(key)
    if not force_refresh and cached and now < cached[0]:
        result = copy.deepcopy(cached[1])
        result["served_from_cache"] = True
        return result
    async with _lock:
        now = time.monotonic()
        cached = _cache.get(key)
        if not force_refresh and cached and now < cached[0]:
            result = copy.deepcopy(cached[1])
            result["served_from_cache"] = True
            return result
        params = [
            ("SERVICE", "WCS"),
            ("VERSION", "2.0.1"),
            ("REQUEST", "GetCoverage"),
            ("COVERAGEID", COVERAGE_ID),
            ("FORMAT", "image/tiff"),
            ("CRS", CRS),
            ("SUBSET", f"x({xmin:.2f},{xmax:.2f})"),
            ("SUBSET", f"y({ymin:.2f},{ymax:.2f})"),
        ]
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True,
                                         headers={"User-Agent": "NivoFusion-Pyrenees/0.6.1 (CNIG public MDT05)"}) as client:
                response = await client.get(WCS_URL, params=params)
                response.raise_for_status()
            content_type = response.headers.get("content-type", "").casefold()
            if "xml" in content_type or "html" in content_type:
                raise ValueError("CNIG WCS returned an XML/HTML exception instead of a GeoTIFF")
            payload = summarize_cnig_mdt05_bytes(response.content, bbox)
            payload["http_status"] = response.status_code
            payload["served_from_cache"] = False
            _cache[key] = (time.monotonic() + 21600, copy.deepcopy(payload))
            return payload
        except (httpx.HTTPError, ValueError, RuntimeError) as exc:
            return {
                "status": "UNAVAILABLE",
                "source_id": "CNIG_MDT05",
                "source_url": WCS_URL,
                "coverage_id": COVERAGE_ID,
                "requested_bbox_utm30": list(bbox),
                "served_from_cache": False,
                "error_code": type(exc).__name__,
                "notice": "CNIG public WCS request or raster QA failed; no terrain values were synthesized.",
            }
