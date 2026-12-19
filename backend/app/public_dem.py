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


def derive_mdt05_terrain_features(
    elevation_m: np.ndarray,
    valid_mask: np.ndarray,
    *,
    pixel_size_m: float = PIXEL_SIZE_M,
    elevation_band_width_m: int = 250,
    flat_slope_epsilon_degrees: float = 0.01,
) -> dict[str, Any]:
    """Derive Horn 3x3 slope/aspect summaries without filling NoData.

    Aspect is downslope azimuth clockwise from true grid north. Only cells whose
    complete 3x3 neighbourhood is valid are scored; edge and NoData-adjacent
    cells are excluded rather than interpolated.
    """
    z = np.asarray(elevation_m, dtype=np.float64)
    valid_input = np.asarray(valid_mask, dtype=bool)
    if z.ndim != 2 or valid_input.ndim != 2 or valid_input.shape != z.shape:
        raise ValueError("terrain_array_and_valid_mask_must_be_matching_2d_arrays")
    valid = valid_input & np.isfinite(z)
    if (not math.isfinite(float(pixel_size_m)) or pixel_size_m <= 0
            or isinstance(elevation_band_width_m, bool)
            or not isinstance(elevation_band_width_m, int)
            or elevation_band_width_m <= 0
            or not math.isfinite(float(flat_slope_epsilon_degrees))
            or flat_slope_epsilon_degrees < 0):
        raise ValueError("terrain_derivative_parameters_invalid")
    if min(z.shape) < 3:
        return {
            "status": "INSUFFICIENT_NEIGHBOURHOOD",
            "algorithm": "HORN_3X3",
            "algorithm_version": "1.0",
            "aspect_convention": "downslope_azimuth_clockwise_from_grid_north_degrees",
            "input_pixel_size_m": float(pixel_size_m),
            "valid_derivative_cells": 0,
            "excluded_edge_or_nodata_cells": int(z.size),
            "slope_degrees": None,
            "aspect_sectors": {},
            "elevation_bands": [],
        }

    windows = np.lib.stride_tricks.sliding_window_view(z, (3, 3))
    valid_windows = np.lib.stride_tricks.sliding_window_view(valid, (3, 3))
    neighbourhood_valid = valid_windows.all(axis=(-2, -1))
    w = windows
    dzdx = ((w[..., 0, 2] + 2.0*w[..., 1, 2] + w[..., 2, 2])
            - (w[..., 0, 0] + 2.0*w[..., 1, 0] + w[..., 2, 0])) / (8.0*pixel_size_m)
    # Rows increase southward in a north-up raster. This is the southward
    # derivative; its sign gives the northward component of the downslope vector.
    dzdy_south = ((w[..., 2, 0] + 2.0*w[..., 2, 1] + w[..., 2, 2])
                  - (w[..., 0, 0] + 2.0*w[..., 0, 1] + w[..., 0, 2])) / (8.0*pixel_size_m)
    slope = np.degrees(np.arctan(np.hypot(dzdx, dzdy_south)))
    aspect = np.mod(np.degrees(np.arctan2(-dzdx, dzdy_south)), 360.0)
    centres = z[1:-1, 1:-1]
    good = neighbourhood_valid & np.isfinite(slope) & np.isfinite(aspect)
    if not np.any(good):
        return {
            "status": "NO_VALID_3X3_NEIGHBOURHOODS",
            "algorithm": "HORN_3X3",
            "algorithm_version": "1.0",
            "aspect_convention": "downslope_azimuth_clockwise_from_grid_north_degrees",
            "input_pixel_size_m": float(pixel_size_m),
            "valid_derivative_cells": 0,
            "excluded_edge_or_nodata_cells": int(z.size),
            "slope_degrees": None,
            "aspect_sectors": {},
            "elevation_bands": [],
        }

    slope_values = slope[good]
    aspect_values = aspect[good]
    centre_values = centres[good]
    sectors = {
        "N": (337.5, 360.0, 0.0, 22.5),
        "NE": (22.5, 67.5),
        "E": (67.5, 112.5),
        "SE": (112.5, 157.5),
        "S": (157.5, 202.5),
        "SW": (202.5, 247.5),
        "W": (247.5, 292.5),
        "NW": (292.5, 337.5),
    }
    flat = slope_values <= flat_slope_epsilon_degrees
    sector_counts = {"FLAT": int(np.count_nonzero(flat))}
    for name, bounds in sectors.items():
        if len(bounds) == 4:
            selected = ((aspect_values >= bounds[0]) | (aspect_values < bounds[3]))
        else:
            selected = (aspect_values >= bounds[0]) & (aspect_values < bounds[1])
        sector_counts[name] = int(np.count_nonzero(selected & ~flat))

    band_min = math.floor(float(np.min(centre_values)) / elevation_band_width_m) * elevation_band_width_m
    band_max = math.floor(float(np.max(centre_values)) / elevation_band_width_m) * elevation_band_width_m
    bands = []
    for lower in range(band_min, band_max + elevation_band_width_m, elevation_band_width_m):
        upper = lower + elevation_band_width_m
        selected = good & (centres >= lower) & (centres < upper)
        if not np.any(selected):
            continue
        band_slope = slope[selected]
        band_aspect = aspect[selected]
        band_flat = band_slope <= flat_slope_epsilon_degrees
        counts = {"FLAT": int(np.count_nonzero(band_flat))}
        for name, bounds in sectors.items():
            if len(bounds) == 4:
                sector_mask = ((band_aspect >= bounds[0]) | (band_aspect < bounds[3]))
            else:
                sector_mask = (band_aspect >= bounds[0]) & (band_aspect < bounds[1])
            counts[name] = int(np.count_nonzero(sector_mask & ~band_flat))
        bands.append({
            "elevation_band_m": [lower, upper],
            "n": int(band_slope.size),
            "slope_degrees": {
                "mean": float(np.mean(band_slope)),
                "median": float(np.median(band_slope)),
                "p90": float(np.percentile(band_slope, 90)),
            },
            "aspect_sector_counts": counts,
        })

    return {
        "status": "AVAILABLE",
        "algorithm": "HORN_3X3",
        "algorithm_version": "1.0",
        "aspect_convention": "downslope_azimuth_clockwise_from_grid_north_degrees",
        "input_pixel_size_m": float(pixel_size_m),
        "flat_slope_epsilon_degrees": float(flat_slope_epsilon_degrees),
        "valid_derivative_cells": int(slope_values.size),
        "excluded_edge_or_nodata_cells": int(z.size - slope_values.size),
        "slope_degrees": {
            "min": float(np.min(slope_values)),
            "median": float(np.median(slope_values)),
            "mean": float(np.mean(slope_values)),
            "p90": float(np.percentile(slope_values, 90)),
            "max": float(np.max(slope_values)),
        },
        "aspect_sectors": sector_counts,
        "elevation_band_width_m": elevation_band_width_m,
        "elevation_bands": bands,
        "notice": "Terrain derivatives from the 5 m bare-earth DEM; not snow-surface, snow-depth, piste-condition or safety observations.",
    }


def summarize_cnig_mdt05_bytes(content: bytes, bbox: tuple[float, float, float, float]) -> dict[str, Any]:
    if not content or len(content) > MAX_BYTES:
        raise ValueError("CNIG raster is empty or exceeds 50 MiB")
    try:
        import rasterio
        from rasterio.io import MemoryFile
    except ImportError as exc:
        raise RuntimeError("rasterio_required_for_cnig_mdt05") from exc
    try:
        with MemoryFile(content) as mem:
            with mem.open() as dataset:
                if dataset.count != 1:
                    raise ValueError("CNIG MDT05 response must contain exactly one elevation band")
                if dataset.crs is None or dataset.crs.to_epsg() != 25830:
                    raise ValueError("CNIG MDT05 response CRS must be EPSG:25830")
                nodata_value = dataset.nodata
                if dataset.width * dataset.height > MAX_PIXELS:
                    raise ValueError("CNIG MDT05 raster exceeds the 1,000,000 pixel processing limit")
                bounds = dataset.bounds
                requested_left, requested_bottom, requested_right, requested_top = bbox
                coverage_tolerance_m = 0.2
                if (
                    bounds.left > requested_left + coverage_tolerance_m
                    or bounds.bottom > requested_bottom + coverage_tolerance_m
                    or bounds.right < requested_right - coverage_tolerance_m
                    or bounds.top < requested_top - coverage_tolerance_m
                ):
                    raise ValueError("CNIG MDT05 raster does not fully cover the requested bbox")
                res_x, res_y = abs(float(dataset.transform.a)), abs(float(dataset.transform.e))
                if not (math.isclose(res_x, PIXEL_SIZE_M, abs_tol=0.1) and
                        math.isclose(res_y, PIXEL_SIZE_M, abs_tol=0.1)):
                    raise ValueError("CNIG MDT05 response must retain 5 m native resolution")
                if (not math.isclose(float(dataset.transform.b), 0.0, abs_tol=1e-9)
                        or not math.isclose(float(dataset.transform.d), 0.0, abs_tol=1e-9)
                        or float(dataset.transform.a) <= 0 or float(dataset.transform.e) >= 0):
                    raise ValueError("CNIG MDT05 terrain derivatives require an unrotated north-up grid")
                band = dataset.read(1, masked=True).astype("float32")
                values = np.asarray(band.filled(np.nan))
                valid = (~np.ma.getmaskarray(band)) & np.isfinite(values)
                samples = values[valid]
                if samples.size == 0:
                    raise ValueError("CNIG MDT05 raster contains no valid terrain cells")
                total = int(dataset.width * dataset.height)
                terrain_features = derive_mdt05_terrain_features(
                    values, valid, pixel_size_m=PIXEL_SIZE_M,
                )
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
                    "nodata_declared": nodata_value is not None,
                    "nodata_value": float(nodata_value) if nodata_value is not None else None,
                    "nodata_pixel_count": total - int(samples.size),
                    "raster_bounds_utm30": [float(bounds.left), float(bounds.bottom), float(bounds.right), float(bounds.top)],
                    "requested_bbox_covered": True,
                    "elevation_m": {
                        "min": float(np.min(samples)),
                        "p10": float(np.percentile(samples, 10)),
                        "median": float(np.median(samples)),
                        "mean": float(np.mean(samples)),
                        "p90": float(np.percentile(samples, 90)),
                        "max": float(np.max(samples)),
                    },
                    "terrain_features": terrain_features,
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
