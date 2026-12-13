"""Live geospatial sources and read-only GPS/DEM analysis.

OSM geometry is community cartography, not operator-certified piste geometry.
Copernicus STAC results are catalogue metadata only. Client-supplied Sentinel
rasters can be processed in memory under declared metadata contracts; products
are not independently authenticated or field-calibrated. Uploaded files are never
persisted.
"""
from __future__ import annotations

import asyncio
import csv
import io
import json
import math
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
import numpy as np
from pyproj import Geod
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import ValidationError

from .catalog import PISTES
from .geospatial import GPSPoint

router = APIRouter(prefix="/api/geospatial", tags=["geospatial-live"])
OVERPASS_URL = "https://overpass-api.de/api/interpreter"
STAC_URL = "https://stac.dataspace.copernicus.eu/v1/search"
MAX_TRACK_BYTES = 5 * 1024 * 1024
MAX_DEM_BYTES = 100 * 1024 * 1024
MAX_SATELLITE_BYTES = 50 * 1024 * 1024
MAX_SATELLITE_TOTAL_BYTES = 100 * 1024 * 1024
MAX_SATELLITE_PIXELS = 5_000_000
SOURCE_WINDOWS = {
    # Approximate search windows around resort reference points; not resort boundaries.
    "formigal": {"bbox": [-0.48, 42.68, -0.25, 42.86], "center": [42.77, -0.36]},
    "panticosa": {"bbox": [-0.34, 42.64, -0.20, 42.76], "center": [42.70, -0.28]},
}
_OSM_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_STAC_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _normal_name(value: Any) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(value or "").casefold()).strip()


def _validate_vertical_datum(value: Any, label: str) -> str:
    datum = str(value or "").strip()
    if _normal_name(datum) in ("", "declarar datum real", "unknown", "desconocido", "none", "null", "n a") or "placeholder" in datum.casefold() or _normal_name(datum).startswith("reemplazar") or "declarar" in _normal_name(datum):
        raise ValueError(f"{label} vertical_datum requires an actual declared value, not a placeholder")
    return datum


def _validate_product_identifier(value: Any, label: str) -> str:
    identifier = str(value or "").strip()
    if not identifier or _normal_name(identifier).startswith("reemplazar") or "placeholder" in identifier.casefold():
        raise ValueError(f"{label} product_id must be an actual product identifier, not a placeholder")
    return identifier


def _catalog_match(name: str, resort: str) -> str | None:
    candidate = _normal_name(name)
    if not candidate:
        return None
    matches = [
        item.id for item in PISTES
        if item.resort == resort and _normal_name(item.name) == candidate
    ]
    return matches[0] if len(matches) == 1 else None


async def fetch_osm_pistes(resort: str) -> dict[str, Any]:
    resort = resort.lower()
    if resort not in SOURCE_WINDOWS:
        raise HTTPException(422, "resort must be formigal or panticosa")
    now = asyncio.get_running_loop().time()
    cached = _OSM_CACHE.get(resort)
    if cached and now - cached[0] < 900:
        return cached[1]
    west, south, east, north = SOURCE_WINDOWS[resort]["bbox"]
    query = (
        "[out:json][timeout:25];("
        f'way["piste:type"="downhill"]({south},{west},{north},{east});'
        ");out tags geom;"
    )
    try:
        async with httpx.AsyncClient(timeout=30.0, headers={"User-Agent": "NivoFusion-Pyrenees/0.6.1 (geospatial research)"}) as client:
            response = await client.post(OVERPASS_URL, data={"data": query})
            response.raise_for_status()
            payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(503, f"OpenStreetMap Overpass unavailable: {type(exc).__name__}") from exc

    features = []
    for element in payload.get("elements", []):
        if element.get("type") != "way":
            continue
        coords = [
            [float(point["lon"]), float(point["lat"])]
            for point in element.get("geometry", [])
            if "lon" in point and "lat" in point
        ]
        if len(coords) < 2:
            continue
        tags = element.get("tags", {})
        name = tags.get("name") or tags.get("piste:name") or f"OSM way {element.get('id')}"
        features.append({
            "type": "Feature",
            "id": f"osm-way-{element.get('id')}",
            "geometry": {"type": "LineString", "coordinates": coords},
            "properties": {
                "osm_id": element.get("id"),
                "name": name,
                "piste_type": tags.get("piste:type"),
                "difficulty": tags.get("piste:difficulty"),
                "grooming": tags.get("piste:grooming"),
                "lit": tags.get("lit"),
                "source": "OpenStreetMap",
                "license": "ODbL",
                "osm_timestamp": element.get("timestamp"),
                "geometry_status": "OSM_COMMUNITY_GEOMETRY_NOT_OPERATOR_VERIFIED",
                "geometry_verification_status": "SIN_GEOMETRIA_VERIFICADA",
                "catalog_piste_id": _catalog_match(name, resort),
            },
        })
    result = {
        "type": "FeatureCollection",
        "features": features,
        "source": "OpenStreetMap Overpass API",
        "license": "ODbL",
        "retrieved_at": _utc_now(),
        "source_status": "available" if features else "no_features_in_search_window",
        "geometry_status": "COMMUNITY_MAPPED_NOT_OPERATOR_OR_GNSS_VERIFIED",
        "search_bbox_wgs84": [west, south, east, north],
        "search_window_notice": "Bounding box is a discovery window around the resort reference point, not an official resort boundary.",
        "attribution": "© OpenStreetMap contributors",
    }
    _OSM_CACHE[resort] = (now, result)
    return result


async def fetch_sentinel_catalogue(resort: str) -> dict[str, Any]:
    resort = resort.lower()
    if resort not in SOURCE_WINDOWS:
        raise HTTPException(422, "resort must be formigal or panticosa")
    now_loop = asyncio.get_running_loop().time()
    cached = _STAC_CACHE.get(resort)
    if cached and now_loop - cached[0] < 1800:
        return cached[1]
    bbox = SOURCE_WINDOWS[resort]["bbox"]
    end = datetime.now(timezone.utc)
    start = end - timedelta(days=30)

    async def search(collection: str):
        body = {
            "collections": [collection],
            "bbox": bbox,
            "datetime": f"{start.isoformat()}/{end.isoformat()}",
            "limit": 10,
            "sortby": [{"field": "properties.datetime", "direction": "desc"}],
        }
        try:
            async with httpx.AsyncClient(timeout=25.0, headers={"User-Agent": "NivoFusion-Pyrenees/0.6.1"}) as client:
                response = await client.post(STAC_URL, json=body)
                response.raise_for_status()
                data = response.json()
            items = []
            for item in data.get("features", []):
                props = item.get("properties", {})
                items.append({
                    "id": item.get("id"),
                    "collection": item.get("collection", collection),
                    "datetime": props.get("datetime"),
                    "platform": props.get("platform"),
                    "instruments": props.get("instruments"),
                    "gsd": props.get("gsd"),
                    "cloud_cover_percent": props.get("eo:cloud_cover"),
                    "orbit_state": props.get("sat:orbit_state"),
                    "polarizations": props.get("sar:polarizations"),
                    "instrument_mode": props.get("sar:instrument_mode"),
                    "assets": sorted((item.get("assets") or {}).keys()),
                    "geometry": item.get("geometry"),
                    "catalogue_item_url": next((link.get("href") for link in item.get("links", []) if link.get("rel") == "self"), None),
                    "pixel_processing": "NOT_PERFORMED",
                    "snow_classification": "NOT_INFERRED",
                })
            return {"status": "available", "items": items, "count": len(items)}
        except (httpx.HTTPError, ValueError) as exc:
            return {"status": "unavailable", "items": [], "count": 0, "error": type(exc).__name__}

    sentinel1, sentinel2 = await asyncio.gather(search("sentinel-1-grd"), search("sentinel-2-l2a"))
    result = {
        "source": "Copernicus Data Space Ecosystem STAC",
        "catalogue_url": "https://stac.dataspace.copernicus.eu/v1/",
        "retrieved_at": _utc_now(),
        "search_bbox_wgs84": bbox,
        "search_window_notice": "Approximate discovery window; not an official resort boundary.",
        "sentinel1_grd": sentinel1,
        "sentinel2_l2a": sentinel2,
        "processing_status": "CATALOGUE_METADATA_ONLY_NO_PIXELS_PROCESSED",
    }
    _STAC_CACHE[resort] = (now_loop, result)
    return result


def _parse_track(filename: str, content: bytes, metadata: dict[str, Any]) -> list[GPSPoint]:
    suffix = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    common = {
        "track_id": metadata.get("track_id") or filename.rsplit(".", 1)[0],
        "source": metadata.get("source", "client_uploaded_track"),
        "horizontal_accuracy_m": metadata.get("horizontal_accuracy_m"),
        "vertical_accuracy_m": metadata.get("vertical_accuracy_m"),
        "vertical_datum": metadata.get("vertical_datum"),
        "crs": metadata.get("crs", "EPSG:4326"),
    }
    try:
        common["vertical_datum"] = _validate_vertical_datum(common.get("vertical_datum"), "GNSS track")
        if suffix == "gpx":
            text = content.decode("utf-8-sig")
            if "<!DOCTYPE" in text.upper() or "<!ENTITY" in text.upper():
                raise ValueError("GPX DTD/ENTITY declarations are prohibited")
            root = ET.fromstring(text)
            records = []
            for node in root.findall(".//{*}trkpt"):
                records.append({
                    **common,
                    "latitude": node.attrib.get("lat"),
                    "longitude": node.attrib.get("lon"),
                    "elevation_m": node.findtext("{*}ele"),
                    "time": node.findtext("{*}time"),
                })
        elif suffix == "geojson":
            payload = json.loads(content)
            features = payload.get("features", []) if payload.get("type") == "FeatureCollection" else [payload]
            records = []
            for feature in features:
                geom = feature.get("geometry") or {}
                props = feature.get("properties") or {}
                coords = geom.get("coordinates") or []
                lines = coords if geom.get("type") == "MultiLineString" else [coords]
                times = props.get("times") or props.get("timestamps") or []
                for line in lines:
                    if len(times) != len(line):
                        raise ValueError("GeoJSON properties.times must match all positions in each LineString")
                    for position, timestamp in zip(line, times):
                        if len(position) < 3:
                            raise ValueError("GeoJSON track positions require [lon,lat,elevation]")
                        records.append({**common, **{k: props[k] for k in common if k in props},
                                        "longitude": position[0], "latitude": position[1],
                                        "elevation_m": position[2], "time": timestamp})
        elif suffix == "csv":
            reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig")))
            if not reader.fieldnames:
                raise ValueError("CSV requires a header")
            records = []
            for row in reader:
                records.append({
                    **common,
                    "latitude": row.get("latitude", row.get("lat")),
                    "longitude": row.get("longitude", row.get("lon")),
                    "elevation_m": row.get("elevation_m", row.get("ele")),
                    "time": row.get("time", row.get("timestamp")),
                })
        else:
            raise ValueError("Track format must be GPX, GeoJSON or CSV")
        if len(records) < 2:
            raise ValueError("Track requires at least two timed positions")
        if len(records) > 100_000:
            raise ValueError("Track exceeds 100,000 position limit")
        points = [GPSPoint.model_validate(record) for record in records]
        if any(b.time <= a.time for a, b in zip(points, points[1:])):
            raise ValueError("Track timestamps must be strictly increasing")
        return points
    except (UnicodeDecodeError, json.JSONDecodeError, ET.ParseError, ValidationError, TypeError) as exc:
        raise ValueError(f"Track validation failed: {type(exc).__name__}: {str(exc)[:180]}") from exc


_WGS84_GEOD = Geod(ellps="WGS84")


def _geodesic_distance_m(a: GPSPoint, b: GPSPoint) -> float:
    _, _, distance = _WGS84_GEOD.inv(a.longitude, a.latitude, b.longitude, b.latitude)
    return float(distance)


def _track_metrics(points: list[GPSPoint]) -> dict[str, Any]:
    distances = [_geodesic_distance_m(a, b) for a, b in zip(points, points[1:])]
    ascent = sum(max(0.0, b.elevation_m - a.elevation_m) for a, b in zip(points, points[1:]))
    descent = sum(max(0.0, a.elevation_m - b.elevation_m) for a, b in zip(points, points[1:]))
    slopes = []
    for distance, a, b in zip(distances, points, points[1:]):
        if distance > 0:
            slopes.append(math.degrees(math.atan2(b.elevation_m - a.elevation_m, distance)))
    return {
        "horizontal_length_m": round(sum(distances), 2),
        "elevation_min_m": min(p.elevation_m for p in points),
        "elevation_max_m": max(p.elevation_m for p in points),
        "cumulative_ascent_gnss_m": round(ascent, 2),
        "cumulative_descent_gnss_m": round(descent, 2),
        "mean_segment_slope_degrees_gnss": round(sum(slopes) / len(slopes), 3) if slopes else None,
        "slope_source": "GNSS_elevation_and_horizontal_distance",
        "point_count": len(points),
        "time_start_utc": min(p.time for p in points).isoformat(),
        "time_end_utc": max(p.time for p in points).isoformat(),
        "measurement_status": "CLIENT_TRACK_SCHEMA_VALIDATED_SOURCE_NOT_AUTHENTICATED",
    }


async def _read_limited(upload: UploadFile, limit: int) -> bytes:
    data = await upload.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, f"{upload.filename} exceeds {limit} byte upload limit")
    if not data:
        raise HTTPException(422, f"{upload.filename} is empty")
    return data


@router.get("/pistes")
async def geospatial_pistes(resort: str = "formigal"):
    return await fetch_osm_pistes(resort)


@router.get("/satellite/catalogue")
async def satellite_catalogue(resort: str = "formigal"):
    return await fetch_sentinel_catalogue(resort)




@router.post("/sentinel1/analyse")
async def analyse_sentinel1_rtc(
    vv_band: UploadFile = File(...),
    metadata_json: str = Form(...),
    vh_band: UploadFile | None = File(default=None),
):
    """Summarize supplied Sentinel-1 RTC gamma0 backscatter rasters.

    Requires a declared radiometrically calibrated and terrain-corrected product.
    Backscatter statistics are not converted into wet-snow or stability labels.
    """
    vv_bytes = await _read_limited(vv_band, MAX_SATELLITE_BYTES)
    vh_bytes = await _read_limited(vh_band, MAX_SATELLITE_BYTES) if vh_band is not None else None
    if vh_bytes is not None and len(vv_bytes) + len(vh_bytes) > MAX_SATELLITE_TOTAL_BYTES:
        raise HTTPException(413, "Combined Sentinel-1 upload exceeds 100 MB")
    try:
        metadata = json.loads(metadata_json)
        required = (
            isinstance(metadata, dict) and metadata.get("product_id") and
            metadata.get("processing_level") == "RTC" and
            metadata.get("radiometric_quantity") == "gamma0_db" and metadata.get("units") in ("dB", "db") and
            metadata.get("terrain_correction_applied") is True and
            metadata.get("orbit_direction") in ("ascending", "descending") and
            metadata.get("incidence_angle_deg") is not None and
            "VV" in metadata.get("polarizations", [])
        )
        if not required or (vh_bytes is not None and "VH" not in metadata.get("polarizations", [])):
            raise ValueError("Require product_id, processing_level=RTC, gamma0_db, terrain_correction_applied=true, orbit, incidence angle and matching VV/VH polarization declarations")
        metadata["product_id"] = _validate_product_identifier(metadata.get("product_id"), "Sentinel-1")
        acquired_at = datetime.fromisoformat(str(metadata.get("acquired_at", "")).replace("Z", "+00:00"))
        if acquired_at.tzinfo is None or acquired_at.utcoffset() is None:
            raise ValueError("Sentinel-1 acquired_at must be timezone-aware")
        incidence_angle = float(metadata["incidence_angle_deg"])
        if not math.isfinite(incidence_angle) or not 0 <= incidence_angle <= 90:
            raise ValueError("Sentinel-1 incidence_angle_deg must be finite and between 0 and 90")
        import rasterio
        from rasterio.io import MemoryFile
        from rasterio.warp import transform as transform_coordinates

        with MemoryFile(vv_bytes) as vv_mem:
            with vv_mem.open() as vv_ds:
                if (vv_ds.crs is None or vv_ds.crs.to_epsg() is None or
                        not vv_ds.crs.is_projected or vv_ds.crs.linear_units not in ("metre", "meter")):
                    raise ValueError("Sentinel-1 RTC raster requires a projected CRS/EPSG with metre units")
                if vv_ds.nodata is None:
                    raise ValueError("Sentinel-1 VV must declare NoData")
                if vv_ds.width * vv_ds.height > MAX_SATELLITE_PIXELS:
                    raise ValueError("Sentinel-1 raster exceeds 5,000,000 pixel processing limit")
                vv = vv_ds.read(1, masked=True).astype("float32")
                valid = (~np.ma.getmaskarray(vv)) & np.isfinite(np.asarray(vv.filled(np.nan)))
                vv_values = np.asarray(vv.filled(np.nan))[valid]
                if not len(vv_values):
                    raise ValueError("Sentinel-1 VV contains no valid pixels")
                vh_stats = None
                if vh_bytes is not None:
                    with MemoryFile(vh_bytes) as vh_mem:
                        with vh_mem.open() as vh_ds:
                            if (vh_ds.crs != vv_ds.crs or vh_ds.transform != vv_ds.transform or
                                    vh_ds.width != vv_ds.width or vh_ds.height != vv_ds.height):
                                raise ValueError("VV and VH rasters must share identical CRS, transform and dimensions")
                            if vh_ds.nodata is None:
                                raise ValueError("Sentinel-1 VH must declare NoData")
                            if vh_ds.width * vh_ds.height > MAX_SATELLITE_PIXELS:
                                raise ValueError("Sentinel-1 VH exceeds 5,000,000 pixel processing limit")
                            vh = vh_ds.read(1, masked=True).astype("float32")
                            vh_valid = (~np.ma.getmaskarray(vh)) & np.isfinite(np.asarray(vh.filled(np.nan)))
                            vh_values = np.asarray(vh.filled(np.nan))[vh_valid]
                            vh_stats = {
                                "valid_pixel_count": int(len(vh_values)),
                                "p10_db": float(np.percentile(vh_values, 10)) if len(vh_values) else None,
                                "median_db": float(np.median(vh_values)) if len(vh_values) else None,
                                "p90_db": float(np.percentile(vh_values, 90)) if len(vh_values) else None,
                            }
                raster_corners = [
                    vv_ds.transform * (0, 0),
                    vv_ds.transform * (vv_ds.width, 0),
                    vv_ds.transform * (vv_ds.width, vv_ds.height),
                    vv_ds.transform * (0, vv_ds.height),
                ]
                corner_lons, corner_lats = transform_coordinates(
                    vv_ds.crs, "EPSG:4326",
                    [corner[0] for corner in raster_corners],
                    [corner[1] for corner in raster_corners],
                )
                ring = [[float(lon), float(lat)] for lon, lat in zip(corner_lons, corner_lats)]
                ring.append(ring[0])
                return {
                    "source": "Sentinel-1 RTC client-supplied rasters",
                    "product_id": metadata["product_id"],
                    "acquired_at": acquired_at.astimezone(timezone.utc).isoformat(),
                    "crs": vv_ds.crs.to_string(),
                    "epsg": vv_ds.crs.to_epsg(),
                    "resolution_x_m": abs(float(vv_ds.res[0])),
                    "resolution_y_m": abs(float(vv_ds.res[1])),
                    "dimensions": [vv_ds.width, vv_ds.height],
                    "footprint_geojson": {"type": "Polygon", "coordinates": [ring]},
                    "orbit_direction": metadata["orbit_direction"],
                    "incidence_angle_deg": incidence_angle,
                    "polarizations": metadata["polarizations"],
                    "radiometric_quantity": "gamma0_db",
                    "terrain_correction_applied": True,
                    "layover_shadow_mask_status": "NOT_PROVIDED_NOT_APPLIED",
                    "vv": {
                        "valid_pixel_count": int(len(vv_values)),
                        "p10_db": float(np.percentile(vv_values, 10)),
                        "median_db": float(np.median(vv_values)),
                        "p90_db": float(np.percentile(vv_values, 90)),
                    },
                    "vh": vh_stats,
                    "persisted": False,
                    "snow_state_inference": "NOT_PERFORMED",
                    "processing_status": "CALIBRATED_BACKSCATTER_SUMMARY_ONLY",
                    "source_status": "CLIENT_SUPPLIED_PRODUCT_METADATA_NOT_AUTHENTICATED",
                }
    except (ValueError, json.JSONDecodeError) as exc:
        raise HTTPException(422, f"Sentinel-1 validation failed: {str(exc)[:180]}") from exc
    except Exception as exc:
        raise HTTPException(422, f"Sentinel-1 raster processing failed: {type(exc).__name__}") from exc


@router.post("/sentinel2/analyse")
async def analyse_sentinel2_l2a(
    green_band: UploadFile = File(...),
    swir_band: UploadFile = File(...),
    scl_band: UploadFile = File(...),
    metadata_json: str = Form(...),
):
    """Process real Sentinel-2 L2A B03/B11/SCL rasters in memory.

    SCL cloud/shadow/no-data classes are excluded. Class 11 is reported as
    product-classified snow/ice, not as snow depth or field-calibrated truth.
    """
    green_bytes = await _read_limited(green_band, MAX_SATELLITE_BYTES)
    swir_bytes = await _read_limited(swir_band, MAX_SATELLITE_BYTES)
    scl_bytes = await _read_limited(scl_band, MAX_SATELLITE_BYTES)
    if len(green_bytes) + len(swir_bytes) + len(scl_bytes) > MAX_SATELLITE_TOTAL_BYTES:
        raise HTTPException(413, "Combined Sentinel-2 upload exceeds 100 MB")
    try:
        metadata = json.loads(metadata_json)
        if (not isinstance(metadata, dict) or not metadata.get("product_id") or
                not metadata.get("acquired_at") or metadata.get("processing_level") != "L2A" or
                metadata.get("radiometric_unit") != "reflectance" or
                not {"B03", "B11", "SCL"}.issubset(set(metadata.get("bands", [])))):
            raise ValueError("metadata_json requires product_id, timezone-aware acquired_at, processing_level=L2A, radiometric_unit=reflectance (physical surface reflectance 0-1.5) and bands B03/B11/SCL")
        metadata["product_id"] = _validate_product_identifier(metadata.get("product_id"), "Sentinel-2")
        acquired_at = datetime.fromisoformat(str(metadata["acquired_at"]).replace("Z", "+00:00"))
        if acquired_at.tzinfo is None or acquired_at.utcoffset() is None:
            raise ValueError("Sentinel-2 acquired_at must be timezone-aware")
        import rasterio
        from rasterio.io import MemoryFile
        from rasterio.warp import transform as transform_coordinates

        with MemoryFile(green_bytes) as green_mem, MemoryFile(swir_bytes) as swir_mem, MemoryFile(scl_bytes) as scl_mem:
            with green_mem.open() as green_ds, swir_mem.open() as swir_ds, scl_mem.open() as scl_ds:
                grids = [(ds.crs, ds.transform, ds.width, ds.height) for ds in (green_ds, swir_ds, scl_ds)]
                if any(ds.crs is None or ds.crs.to_epsg() is None for ds in (green_ds, swir_ds, scl_ds)):
                    raise ValueError("All Sentinel-2 bands must have a resolvable CRS/EPSG")
                if not (grids[0] == grids[1] == grids[2]):
                    raise ValueError("B03, B11 and SCL rasters must share identical CRS, transform and dimensions")
                if any(ds.nodata is None for ds in (green_ds, swir_ds, scl_ds)):
                    raise ValueError("All Sentinel-2 rasters must declare NoData")
                if green_ds.width * green_ds.height > MAX_SATELLITE_PIXELS:
                    raise ValueError("Sentinel-2 raster exceeds 5,000,000 pixel processing limit")
                if not green_ds.crs.is_projected or green_ds.crs.linear_units not in ("metre", "meter"):
                    raise ValueError("Sentinel-2 processing requires a projected CRS with metre units")
                if abs(green_ds.res[0]) > 20 or abs(green_ds.res[1]) > 20:
                    raise ValueError("Sentinel-2 rasters must share a grid no coarser than 20 m")
                green = green_ds.read(1, masked=True).astype("float32")
                swir = swir_ds.read(1, masked=True).astype("float32")
                scl = scl_ds.read(1, masked=True)
                total = int(green.size)
                scl_data = np.asarray(scl.filled(0), dtype="uint8")
                invalid_scl = ~np.isin(scl_data, [2, 4, 5, 6, 11])
                green_values = np.asarray(green.filled(np.nan))
                swir_values = np.asarray(swir.filled(np.nan))
                green_valid_values = green_values[~np.ma.getmaskarray(green)]
                swir_valid_values = swir_values[~np.ma.getmaskarray(swir)]
                if (np.any((green_valid_values < 0) | (green_valid_values > 1.5)) or
                    np.any((swir_valid_values < 0) | (swir_valid_values > 1.5))):
                    raise ValueError("B03/B11 values must be physical surface reflectance in [0, 1.5], not scaled DN")
                masked = (
                    np.ma.getmaskarray(green) |
                    np.ma.getmaskarray(swir) |
                    np.ma.getmaskarray(scl) |
                    invalid_scl
                )
                denominator = np.asarray(green.filled(np.nan)) + np.asarray(swir.filled(np.nan))
                numerator = np.asarray(green.filled(np.nan)) - np.asarray(swir.filled(np.nan))
                with np.errstate(divide="ignore", invalid="ignore"):
                    ndsi = numerator / denominator
                valid = (~masked) & np.isfinite(ndsi) & (denominator != 0)
                valid_count = int(valid.sum())
                values = ndsi[valid]
                snow_count = int(((scl_data == 11) & valid).sum())
                cloud_shadow_count = int(np.isin(scl_data, [3, 8, 9, 10]).sum())
                raster_corners = [
                    green_ds.transform * (0, 0),
                    green_ds.transform * (green_ds.width, 0),
                    green_ds.transform * (green_ds.width, green_ds.height),
                    green_ds.transform * (0, green_ds.height),
                ]
                corner_lons, corner_lats = transform_coordinates(
                    green_ds.crs, "EPSG:4326",
                    [corner[0] for corner in raster_corners],
                    [corner[1] for corner in raster_corners],
                )
                ring = [[float(lon), float(lat)] for lon, lat in zip(corner_lons, corner_lats)]
                ring.append(ring[0])
                footprint = {"type": "Polygon", "coordinates": [ring]}
                return {
                    "source": "Sentinel-2 L2A client-supplied rasters",
                    "product_id": metadata["product_id"],
                    "acquired_at": acquired_at.astimezone(timezone.utc).isoformat(),
                    "crs": green_ds.crs.to_string(),
                    "epsg": green_ds.crs.to_epsg(),
                    "resolution_x_m": abs(float(green_ds.res[0])),
                    "resolution_y_m": abs(float(green_ds.res[1])),
                    "dimensions": [green_ds.width, green_ds.height],
                    "footprint_geojson": footprint,
                    "footprint_status": "DERIVED_FROM_RASTER_GEOREFERENCE",
                    "valid_pixel_fraction": valid_count / total if total else 0,
                    "cloud_shadow_masked_fraction": cloud_shadow_count / total if total else 0,
                    "scl_masked_pixel_count": int(invalid_scl.sum()),
                    "nodata_masked_pixel_count": int((np.ma.getmaskarray(green) | np.ma.getmaskarray(swir) | np.ma.getmaskarray(scl)).sum()),
                    "nodata_mask_applied": True,
                    "scl_masked_classes": [0, 1, 3, 7, 8, 9, 10],
                    "scl_snow_ice_class": 11,
                    "scl_snow_ice_fraction_of_valid_pixels": snow_count / valid_count if valid_count else None,
                    "ndsi_valid_pixel_p10": float(np.percentile(values, 10)) if valid_count else None,
                    "ndsi_valid_pixel_median": float(np.median(values)) if valid_count else None,
                    "ndsi_valid_pixel_p90": float(np.percentile(values, 90)) if valid_count else None,
                    "pixel_count": total,
                    "valid_pixel_count": valid_count,
                    "cloud_mask_source": "Sentinel-2 L2A Scene Classification Layer (SCL)",
                    "terrain_shadow_mask_status": "NOT_PROVIDED_NOT_APPLIED",
                    "snow_interpretation": "SCL class 11 product label only; no snow depth, density or field calibration inferred",
                    "persisted": False,
                    "source_status": "CLIENT_SUPPLIED_PRODUCT_METADATA_NOT_AUTHENTICATED",
                    "processing_status": "PIXELS_PROCESSED_IN_MEMORY",
                }
    except (ValueError, json.JSONDecodeError) as exc:
        raise HTTPException(422, f"Sentinel-2 validation failed: {str(exc)[:180]}") from exc
    except Exception as exc:
        raise HTTPException(422, f"Sentinel-2 raster processing failed: {type(exc).__name__}") from exc


@router.post("/track/analyse")
async def analyse_uploaded_track(
    track_file: UploadFile = File(...),
    metadata_json: str = Form(...),
    dem_file: UploadFile | None = File(default=None),
    dem_metadata_json: str | None = Form(default=None),
):
    """Analyse real uploaded GNSS track and optionally sample a real DEM COG.

    Files are processed in memory only. No DB writes, no persistent file storage.
    """
    track_bytes = await _read_limited(track_file, MAX_TRACK_BYTES)
    try:
        track_metadata = json.loads(metadata_json)
        if not isinstance(track_metadata, dict):
            raise ValueError("metadata_json must be a JSON object")
        points = _parse_track(track_file.filename or "track.gpx", track_bytes, track_metadata)
    except (ValueError, json.JSONDecodeError) as exc:
        raise HTTPException(422, str(exc)) from exc

    result: dict[str, Any] = {
        "track": _track_metrics(points),
        "track_geojson": {
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": [[p.longitude, p.latitude, p.elevation_m] for p in points]},
            "properties": {"track_id": points[0].track_id, "source": points[0].source,
                           "geometry_status": "CLIENT_UPLOADED_TRACK_SCHEMA_VALIDATED_NOT_AUTHENTICATED",
                           "vertical_datum": points[0].vertical_datum},
        },
        "dem": {"status": "AUSENTE_NO_VERIFICADO", "sample_count": 0},
        "persisted": False,
        "calibration_status": "NOT_CALIBRATED",
    }

    if dem_file is not None:
        dem_bytes = await _read_limited(dem_file, MAX_DEM_BYTES)
        try:
            dem_metadata = json.loads(dem_metadata_json or "{}")
            if not isinstance(dem_metadata, dict):
                raise ValueError("DEM metadata must be a JSON object")
            dem_metadata["vertical_datum"] = _validate_vertical_datum(dem_metadata.get("vertical_datum"), "DEM")
            dem_metadata["product_id"] = _validate_product_identifier(dem_metadata.get("product_id"), "DEM")
            dem_metadata["source"] = _validate_product_identifier(dem_metadata.get("source"), "DEM source")
            if not dem_metadata.get("acquired_at"):
                raise ValueError("DEM metadata requires acquired_at")
            dem_acquired_at = datetime.fromisoformat(str(dem_metadata["acquired_at"]).replace("Z", "+00:00"))
            if dem_acquired_at.tzinfo is None or dem_acquired_at.utcoffset() is None:
                raise ValueError("DEM acquired_at must be timezone-aware")
            import rasterio
            from rasterio.io import MemoryFile
            from rasterio.warp import transform as transform_coordinates

            with MemoryFile(dem_bytes) as memory_file:
                with memory_file.open() as dataset:
                    if dataset.crs is None or dataset.crs.to_epsg() is None:
                        raise ValueError("DEM must declare a resolvable CRS/EPSG")
                    if dataset.count < 1:
                        raise ValueError("DEM has no raster bands")
                    if dataset.width * dataset.height > 25_000_000:
                        raise ValueError("DEM exceeds 25,000,000 pixel processing limit")
                    if abs(dataset.res[0]) <= 0 or abs(dataset.res[1]) <= 0:
                        raise ValueError("DEM resolution must be positive")
                    if dataset.nodata is None:
                        raise ValueError("DEM must declare NoData; zero is not treated as NoData")
                    band_units = dataset.units[0] if dataset.units else dem_metadata.get("units")
                    if band_units not in ("m", "metre", "meter", "meters"):
                        raise ValueError("DEM band units must explicitly be metres")
                    if not dataset.crs.is_projected or dataset.crs.linear_units not in ("metre", "meter"):
                        raise ValueError("DEM must use a projected CRS with metre units to derive terrain slope/aspect")
                    if abs(dataset.transform.b) > 1e-9 or abs(dataset.transform.d) > 1e-9:
                        raise ValueError("DEM must be north-up and unrotated for the 3x3 slope/aspect derivative")
                    xs, ys = transform_coordinates(
                        "EPSG:4326", dataset.crs,
                        [p.longitude for p in points], [p.latitude for p in points],
                    )
                    samples = list(dataset.sample(zip(xs, ys), indexes=1, masked=True))
                    dem_values, sample_errors, terrain_slope, terrain_aspect = [], [], [], []
                    from rasterio.windows import Window
                    for index, (sample, x, y) in enumerate(zip(samples, xs, ys)):
                        if np.ma.is_masked(sample[0]):
                            dem_values.append(None)
                            sample_errors.append(index + 1)
                            terrain_slope.append(None)
                            terrain_aspect.append(None)
                            continue
                        value = float(sample[0])
                        if not math.isfinite(value) or value == dataset.nodata:
                            dem_values.append(None)
                            sample_errors.append(index + 1)
                            terrain_slope.append(None)
                            terrain_aspect.append(None)
                            continue
                        dem_values.append(value)
                        col, row = dataset.index(x, y)
                        window = Window(col - 1, row - 1, 3, 3)
                        neighborhood = dataset.read(1, window=window, masked=True, boundless=False)
                        if neighborhood.shape != (3, 3) or np.ma.getmaskarray(neighborhood).any():
                            terrain_slope.append(None)
                            terrain_aspect.append(None)
                            continue
                        z = np.asarray(neighborhood, dtype="float64")
                        dz_drow, dz_dcol = np.gradient(z, abs(float(dataset.res[1])), abs(float(dataset.res[0])))
                        dz_dn = -float(dz_drow[1, 1])
                        dz_de = float(dz_dcol[1, 1])
                        gradient = math.hypot(dz_de, dz_dn)
                        terrain_slope.append(round(math.degrees(math.atan(gradient)), 3))
                        # Aspect is undefined on a flat cell; otherwise downslope azimuth from grid north.
                        terrain_aspect.append(
                            None if gradient < 1e-9 else
                            round((math.degrees(math.atan2(-dz_de, -dz_dn)) + 360.0) % 360.0, 2)
                        )
                    valid = [value for value in dem_values if value is not None]
                    dem_result = {
                        "status": "sampled" if valid else "no_valid_coverage",
                        "product_id": dem_metadata["product_id"],
                        "source": dem_metadata["source"],
                        "acquired_at": dem_acquired_at.astimezone(timezone.utc).isoformat(),
                        "crs": dataset.crs.to_string(),
                        "epsg": dataset.crs.to_epsg(),
                        "resolution_x_m": abs(float(dataset.res[0])),
                        "resolution_y_m": abs(float(dataset.res[1])),
                        "vertical_datum": dem_metadata["vertical_datum"],
                        "units": band_units,
                        "nodata": dataset.nodata,
                        "mask": "NoData samples retained as null; never replaced by zero",
                        "sample_count": len(valid),
                        "missing_sample_indices_1based": sample_errors[:100],
                        "elevation_min_m": min(valid) if valid else None,
                        "elevation_max_m": max(valid) if valid else None,
                        "elevation_samples_m": dem_values,
                        "terrain_slope_degrees_per_track_point": terrain_slope,
                        "terrain_aspect_degrees_clockwise_from_grid_north_per_track_point": terrain_aspect,
                        "terrain_derivative_status": "3x3_local_gradient_only_where_all_pixels_are_valid",
                        "source_status": "CLIENT_SUPPLIED_DEM_FILE_METADATA_DECLARED_NOT_AUTHENTICATED",
                    }
                    result["dem"] = dem_result
                    if valid and len(valid) == len(points):
                        distances = [_geodesic_distance_m(a, b) for a, b in zip(points, points[1:])]
                        slopes = [
                            math.degrees(math.atan2(bz - az, distance))
                            for az, bz, distance in zip(valid, valid[1:], distances) if distance > 0
                        ]
                        result["dem"]["mean_track_slope_degrees"] = round(sum(slopes) / len(slopes), 3) if slopes else None
                        result["dem"]["slope_source"] = "sampled_DEM_elevation_and_GNSS_horizontal_distance"
        except (ImportError, ValueError, json.JSONDecodeError) as exc:
            raise HTTPException(422, f"DEM analysis failed: {type(exc).__name__}: {str(exc)[:180]}") from exc
        except Exception as exc:
            raise HTTPException(422, f"DEM raster could not be inspected: {type(exc).__name__}") from exc

    return result
