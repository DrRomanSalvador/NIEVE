"""Public Sentinel-2 L2A COG acquisition and snow-cover screening.

Uses the anonymous Earth Search STAC API and public AWS COG assets. Outputs
satellite-derived coverage classifications only; never snow depth, SWE or piste
operability. No account, token or persistent storage is required.
"""
from __future__ import annotations

import asyncio
import hashlib
import math
import re
from datetime import datetime, timezone
from urllib.parse import urlparse

import httpx
import numpy as np

STAC_SEARCH_URL = "https://earth-search.aws.element84.com/v1/search"
COLLECTION_ID = "sentinel-2-c1-l2a"
ALLOWED_ASSET_HOSTS = {
    "sentinel-cogs.s3.us-west-2.amazonaws.com",
    "e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com",
}
SOURCE_ID = "EARTH_SEARCH_SENTINEL2_C1_L2A"
SOURCE_URL = "https://registry.opendata.aws/sentinel-2-l2a-cogs/"
LICENSE_URL = "https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice"
LICENSE_STATUS = "OPEN_LEGAL_NOTICE_STAC_METADATA_CONFLICT_REVIEW_REQUIRED"
ATTRIBUTION = "Contains modified Copernicus Sentinel data [acquisition year]."
TIMEOUT = httpx.Timeout(25.0, connect=8.0)
MAX_STAC_RESPONSE_BYTES = 5 * 1024 * 1024
MAX_BBOX_AREA_DEG2 = 0.25
MAX_QUERY_DAYS = 90
MAX_WINDOW_PIXELS = 250_000
NDSI_SNOW_THRESHOLD = 0.4
VALID_LAND_SCL_CLASSES = (4, 5, 11)
CLOUD_SHADOW_SCL_CLASSES = (3, 8, 9, 10)


def validate_sentinel2_query(
    west: float, south: float, east: float, north: float,
    start_date: str, end_date: str, cloud_cover_max: float = 80.0,
) -> dict:
    values = (west, south, east, north, cloud_cover_max)
    if not all(math.isfinite(float(value)) for value in values):
        raise ValueError("sentinel2_query_values_must_be_finite")
    if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
        raise ValueError("sentinel2_bbox_invalid")
    if (east-west)*(north-south) > MAX_BBOX_AREA_DEG2:
        raise ValueError("sentinel2_bbox_exceeds_area_limit")
    if not 0 <= cloud_cover_max <= 100:
        raise ValueError("sentinel2_cloud_cover_limit_invalid")
    try:
        start = datetime.fromisoformat(start_date.replace("Z", "+00:00"))
        end = datetime.fromisoformat(end_date.replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError) as exc:
        raise ValueError("sentinel2_dates_must_be_iso8601") from exc
    if start.tzinfo is None or end.tzinfo is None:
        raise ValueError("sentinel2_dates_must_include_timezone")
    if end < start or (end-start).total_seconds() > MAX_QUERY_DAYS*86400:
        raise ValueError("sentinel2_date_range_invalid_or_too_wide")
    return {
        "bbox": [float(west), float(south), float(east), float(north)],
        "datetime": f"{start.astimezone(timezone.utc).isoformat()}/{end.astimezone(timezone.utc).isoformat()}",
        "cloud_cover_max": float(cloud_cover_max),
    }


def _asset_url(item: dict, key: str) -> str:
    asset = item.get("assets", {}).get(key)
    href = asset.get("href") if isinstance(asset, dict) else None
    parsed = urlparse(str(href or ""))
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_ASSET_HOSTS:
        raise ValueError(f"sentinel2_asset_host_rejected:{key}")
    if not parsed.path.casefold().endswith((".tif", ".tiff")):
        raise ValueError(f"sentinel2_asset_format_rejected:{key}")
    return href


def _mgrs_tile_id(item: dict) -> str | None:
    """Return the STAC MGRS tile, falling back to the canonical Sentinel item ID."""
    properties = item.get("properties") or {}
    declared = properties.get("s2:mgrs_tile")
    if isinstance(declared, str) and re.fullmatch(r"\\d{2}[A-Z]{3}", declared):
        return declared
    match = re.search(r"_T(\\d{2}[A-Z]{3})_", str(item.get("id") or ""))
    return match.group(1) if match else None


def _asset_scale_offset(item: dict, key: str, dataset) -> tuple[float, float]:
    asset = item.get("assets", {}).get(key, {})
    bands = asset.get("raster:bands") or []
    band = bands[0] if bands and isinstance(bands[0], dict) else {}
    scale = dataset.scales[0] if dataset.scales and dataset.scales[0] not in (None, 1.0) else band.get("scale", 1.0)
    offset = dataset.offsets[0] if dataset.offsets and dataset.offsets[0] not in (None, 0.0) else band.get("offset", 0.0)
    scale, offset = float(scale), float(offset)
    if not math.isfinite(scale) or not math.isfinite(offset):
        raise ValueError("sentinel2_asset_scale_or_offset_invalid")
    return scale, offset


def process_sentinel2_cog_item(
    item: dict, *, bbox_wgs84: list[float],
    ndsi_threshold: float = NDSI_SNOW_THRESHOLD,
) -> dict:
    """Read a bounded 20 m COG window and compute NDSI/SCL snow-cover summaries."""
    if not isinstance(item, dict) or not item.get("id"):
        raise ValueError("sentinel2_stac_item_identity_missing")
    if not isinstance(bbox_wgs84, (list, tuple)) or len(bbox_wgs84) != 4:
        raise ValueError("sentinel2_processing_bbox_invalid")
    if not all(math.isfinite(float(value)) for value in bbox_wgs84):
        raise ValueError("sentinel2_processing_bbox_invalid")
    west, south, east, north = map(float, bbox_wgs84)
    if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
        raise ValueError("sentinel2_processing_bbox_invalid")
    if not math.isfinite(float(ndsi_threshold)) or not -1 <= ndsi_threshold <= 1:
        raise ValueError("sentinel2_ndsi_threshold_invalid")
    try:
        import rasterio
        from rasterio.enums import Resampling
        from rasterio.vrt import WarpedVRT
        from rasterio.windows import Window, from_bounds
    except ImportError as exc:
        raise RuntimeError("rasterio_required_for_sentinel2_cog") from exc

    urls = {key: _asset_url(item, key) for key in ("green", "swir16", "scl")}
    try:
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
            with rasterio.open(urls["swir16"]) as swir_ds:
                if swir_ds.crs is None or swir_ds.count != 1:
                    raise ValueError("sentinel2_swir_asset_crs_or_band_invalid")
                if not swir_ds.crs.is_projected or swir_ds.crs.linear_units.casefold() not in ("metre", "meter"):
                    raise ValueError("sentinel2_swir_crs_must_be_projected_metres")
                transform = swir_ds.transform
                if (abs(float(transform.b)) > 1e-9 or abs(float(transform.d)) > 1e-9
                        or float(transform.a) <= 0 or float(transform.e) >= 0):
                    raise ValueError("sentinel2_swir_grid_must_be_north_up")
                if (not math.isclose(abs(float(transform.a)), 20.0, abs_tol=1e-6)
                        or not math.isclose(abs(float(transform.e)), 20.0, abs_tol=1e-6)):
                    raise ValueError("sentinel2_swir_resolution_must_be_20")
                from pyproj import Transformer
                transformer = Transformer.from_crs("EPSG:4326", swir_ds.crs, always_xy=True)
                west, south, east, north = bbox_wgs84
                corners = [
                    transformer.transform(west, south), transformer.transform(west, north),
                    transformer.transform(east, south), transformer.transform(east, north),
                ]
                if not all(math.isfinite(float(value)) for pair in corners for value in pair):
                    raise ValueError("sentinel2_bbox_projection_failed")
                xs, ys = zip(*corners)
                bounds = (min(xs), min(ys), max(xs), max(ys))
                requested_window = from_bounds(*bounds, transform=swir_ds.transform)
                # Never clip an out-of-scene request and then report the smaller
                # raster fragment as if it represented the complete requested AOI.
                epsilon = 1e-6
                if (requested_window.col_off < -epsilon or requested_window.row_off < -epsilon
                        or requested_window.col_off + requested_window.width > swir_ds.width + epsilon
                        or requested_window.row_off + requested_window.height > swir_ds.height + epsilon):
                    raise ValueError("sentinel2_requested_bbox_not_fully_covered_by_swir_asset")
                col0, row0 = math.floor(max(0.0, requested_window.col_off)), math.floor(max(0.0, requested_window.row_off))
                col1 = math.ceil(min(float(swir_ds.width), requested_window.col_off + requested_window.width))
                row1 = math.ceil(min(float(swir_ds.height), requested_window.row_off + requested_window.height))
                if col1 <= col0 or row1 <= row0:
                    raise ValueError("sentinel2_scene_does_not_intersect_requested_bbox")
                window = Window(col0, row0, col1-col0, row1-row0)
                if window.width*window.height > MAX_WINDOW_PIXELS:
                    raise ValueError("sentinel2_window_exceeds_pixel_limit")
                swir_masked = swir_ds.read(1, window=window, masked=True).astype("float32")
                swir_scale, swir_offset = _asset_scale_offset(item, "swir16", swir_ds)
                swir = np.asarray(swir_masked.filled(np.nan))*swir_scale + swir_offset
                target_transform = swir_ds.window_transform(window)
                target_crs = swir_ds.crs
                width, height = int(window.width), int(window.height)

                with rasterio.open(urls["green"]) as green_ds:
                    if green_ds.count != 1:
                        raise ValueError("sentinel2_green_asset_band_invalid")
                    with WarpedVRT(
                        green_ds, crs=target_crs, transform=target_transform,
                        width=width, height=height, resampling=Resampling.bilinear,
                        nodata=0,
                    ) as green_vrt:
                        green_masked = green_vrt.read(1, masked=True).astype("float32")
                    green_scale, green_offset = _asset_scale_offset(item, "green", green_ds)
                    green = np.asarray(green_masked.filled(np.nan))*green_scale + green_offset

                with rasterio.open(urls["scl"]) as scl_ds:
                    if scl_ds.count != 1:
                        raise ValueError("sentinel2_scl_asset_band_invalid")
                    with WarpedVRT(
                        scl_ds, crs=target_crs, transform=target_transform,
                        width=width, height=height, resampling=Resampling.nearest,
                        nodata=0,
                    ) as scl_vrt:
                        scl_masked = scl_vrt.read(1, masked=True)
                    scl = np.asarray(scl_masked.filled(0), dtype=np.uint8)

                swir_valid = np.isfinite(swir) & ~np.ma.getmaskarray(swir_masked)
                green_valid = np.isfinite(green) & ~np.ma.getmaskarray(green_masked)
                scl_valid = np.isin(scl, VALID_LAND_SCL_CLASSES) & ~np.ma.getmaskarray(scl_masked)
                valid = swir_valid & green_valid & scl_valid
                denominator = green + swir
                valid &= np.isfinite(denominator) & (np.abs(denominator) > 1e-6)
                total = int(width*height)
                valid_count = int(np.count_nonzero(valid))
                if valid_count == 0:
                    raise ValueError("sentinel2_no_valid_land_pixels_after_quality_mask")
                ndsi = np.full(green.shape, np.nan, dtype=np.float32)
                ndsi[valid] = (green[valid]-swir[valid])/denominator[valid]
                ndsi_snow = valid & (ndsi >= ndsi_threshold)
                scl_snow = valid & (scl == 11)
                cloud_shadow = np.isin(scl, CLOUD_SHADOW_SCL_CLASSES)
                digest = hashlib.sha256()
                digest.update(np.asarray(green, dtype="<f4").tobytes())
                digest.update(np.asarray(swir, dtype="<f4").tobytes())
                digest.update(np.asarray(scl, dtype="u1").tobytes())
                properties = item.get("properties") or {}
                acquired = properties.get("datetime")
                if not acquired:
                    raise ValueError("sentinel2_acquisition_datetime_missing")
                acquired_dt = datetime.fromisoformat(str(acquired).replace("Z", "+00:00"))
                if acquired_dt.tzinfo is None:
                    raise ValueError("sentinel2_acquisition_datetime_timezone_missing")
                now = datetime.now(timezone.utc)
                valid_land_fraction = valid_count/total
                return {
                    "status": "AVAILABLE",
                    "source_id": SOURCE_ID,
                    "provider": "Copernicus Sentinel-2 L2A via AWS Open Data / Earth Search",
                    "source_url": SOURCE_URL,
                    "license_url": LICENSE_URL,
                    "license_status": LICENSE_STATUS,
                    "attribution": ATTRIBUTION.replace("[acquisition year]", str(acquired_dt.year)),
                    "collection_id": COLLECTION_ID,
                    "item_id": str(item["id"]),
                    "item_url": next((link.get("href") for link in item.get("links", [])
                                      if link.get("rel") == "self"), None),
                    "platform": properties.get("platform"),
                    "tile_id": _mgrs_tile_id(item),
                    "item_bbox_wgs84": item.get("bbox"),
                    "selection_policy": "LATEST_ACQUISITION_AMONG_FULL_AOI_AND_CLOUD_LIMIT_CANDIDATES",
                    "acquired_at_utc": acquired_dt.astimezone(timezone.utc).isoformat(),
                    "retrieved_at_utc": now.isoformat(),
                    "age_seconds": max(0.0, (now-acquired_dt.astimezone(timezone.utc)).total_seconds()),
                    "cloud_cover_percent": properties.get("eo:cloud_cover"),
                    "crs": str(target_crs),
                    "pixel_size_m": 20,
                    "window_shape": {"width": width, "height": height},
                    "requested_bbox_wgs84": bbox_wgs84,
                    "valid_land_pixels": valid_count,
                    "total_pixels": total,
                    "valid_land_fraction": valid_land_fraction,
                    "quality_mask": {
                        "scl_valid_land_classes": list(VALID_LAND_SCL_CLASSES),
                        "scl_cloud_shadow_classes": list(CLOUD_SHADOW_SCL_CLASSES),
                        "excluded_pixel_count": total-valid_count,
                        "cloud_shadow_pixel_count": int(np.count_nonzero(cloud_shadow)),
                    },
                    "ndsi_screening": {
                        "threshold": float(ndsi_threshold),
                        "snow_pixel_count": int(np.count_nonzero(ndsi_snow)),
                        "fractional_snow_cover": float(np.count_nonzero(ndsi_snow)/valid_count),
                        "ndsi_median": float(np.nanmedian(ndsi[valid])),
                        "ndsi_p90": float(np.nanpercentile(ndsi[valid], 90)),
                        "semantics": "NDSI_SCREENING_CLASSIFICATION_NOT_FIELD_MEASUREMENT",
                    },
                    "scl_product_classification": {
                        "snow_ice_pixel_count": int(np.count_nonzero(scl_snow)),
                        "snow_ice_fraction": float(np.count_nonzero(scl_snow)/valid_count),
                        "semantics": "SENTINEL_2_SCL_CLASS_11_PRODUCT_CLASSIFICATION",
                    },
                    "window_sha256": digest.hexdigest(),
                    "asset_urls": urls,
                    "notice": (
                        "Satellite-derived snow-cover classifications only. No snow depth, "
                        "SWE, density, snowpack stability, piste continuity or operational status "
                        "is inferred. NDSI threshold screening is not an independently validated "
                        "fractional snow-cover product."
                    ),
                }
    except (OSError, rasterio.errors.RasterioError) as exc:
        raise ValueError("sentinel2_cog_read_failed") from exc


async def fetch_public_sentinel2_snow_cover(
    west: float, south: float, east: float, north: float, *,
    start_date: str, end_date: str, cloud_cover_max: float = 80.0,
    ndsi_threshold: float = NDSI_SNOW_THRESHOLD,
    stac_client: httpx.AsyncClient | None = None,
) -> dict:
    query = validate_sentinel2_query(
        west, south, east, north, start_date, end_date, cloud_cover_max,
    )
    body = {
        "collections": [COLLECTION_ID],
        "bbox": query["bbox"],
        "datetime": query["datetime"],
        "limit": 20,
        "query": {"eo:cloud_cover": {"lte": query["cloud_cover_max"]}},
    }
    owns_client = stac_client is None
    client = stac_client or httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True)
    try:
        response = await client.post(STAC_SEARCH_URL, json=body)
        response.raise_for_status()
        if len(response.content) > MAX_STAC_RESPONSE_BYTES:
            raise ValueError("sentinel2_stac_response_oversized")
        payload = response.json()
        items = payload.get("features") if isinstance(payload, dict) else None
        if not isinstance(items, list):
            raise ValueError("sentinel2_stac_feature_collection_invalid")
        west, south, east, north = query["bbox"]
        candidates = []
        for item in items:
            props = item.get("properties") or {}
            bbox = item.get("bbox")
            if not isinstance(bbox, list) or len(bbox) < 4:
                continue
            if not (bbox[0] <= west and bbox[1] <= south and bbox[2] >= east and bbox[3] >= north):
                continue
            cloud = props.get("eo:cloud_cover")
            try:
                cloud = float(cloud)
            except (TypeError, ValueError):
                continue
            if not math.isfinite(cloud) or cloud > cloud_cover_max:
                continue
            if not all(key in item.get("assets", {}) for key in ("green", "swir16", "scl")):
                continue
            candidates.append(item)
        if not candidates:
            return {
                "status": "NO_COVERING_SCENE",
                "source_id": SOURCE_ID,
                "collection_id": COLLECTION_ID,
                "query": query,
                "candidate_count": len(items),
                "notice": "No scene with full bbox coverage, required assets and cloud limit was found; no pixels were synthesized.",
            }
        candidates.sort(key=lambda item: str((item.get("properties") or {}).get("datetime") or ""), reverse=True)
        selected = candidates[0]
    except httpx.HTTPError as exc:
        return {
            "status": "UNAVAILABLE",
            "source_id": SOURCE_ID,
            "collection_id": COLLECTION_ID,
            "query": query,
            "error_type": type(exc).__name__,
            "notice": "Earth Search STAC request failed; no satellite values were synthesized.",
        }
    finally:
        if owns_client:
            await client.aclose()
    result = await asyncio.to_thread(
        process_sentinel2_cog_item, selected,
        bbox_wgs84=query["bbox"], ndsi_threshold=ndsi_threshold,
    )
    result["query"] = query
    result["candidate_count"] = len(candidates)
    return result
