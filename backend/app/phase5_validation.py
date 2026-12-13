"""Read-only validation endpoint for station pilot files. No ingestion or persistence."""
from __future__ import annotations

import csv
import io
import json
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .geospatial import GPSPoint, RasterAssetMetadata
from .phase5_schema import StationObservation

router = APIRouter(prefix="/api/phase5", tags=["phase5-pilot"])
geo_router = APIRouter(prefix="/api/geospatial", tags=["geospatial"])
MAX_CONTENT_CHARS = 5_000_000


class ValidationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["gpx", "geojson", "gps_csv", "snow_csv", "snow_json", "raster_metadata"]
    filename: str = Field(min_length=1, max_length=255)
    content: str = Field(max_length=MAX_CONTENT_CHARS)
    metadata: dict[str, Any] | None = None


def _error(index: int, exc: Exception) -> dict[str, Any]:
    if isinstance(exc, ValidationError):
        return {
            "record": index,
            "errors": [
                {"field": ".".join(str(part) for part in item.get("loc", ())),
                 "message": item.get("msg", "Invalid value")}
                for item in exc.errors()[:12]
            ],
        }
    return {"record": index, "errors": [{"field": "file", "message": str(exc)[:240]}]}


def _validate_records(records: list[Any], model: type[BaseModel]) -> dict[str, Any]:
    accepted, errors = 0, []
    for index, record in enumerate(records, 1):
        try:
            model.model_validate(record)
            accepted += 1
        except (ValidationError, TypeError, ValueError) as exc:
            errors.append(_error(index, exc))
    rejected = len(records) - accepted
    return {
        "status": "valid" if records and rejected == 0 else ("partial" if accepted else "rejected"),
        "record_count": len(records),
        "accepted": accepted,
        "rejected": rejected,
        "errors": errors[:50],
    }


def _snow_records(request: ValidationRequest) -> list[dict[str, Any]]:
    if request.kind == "snow_csv":
        reader = csv.DictReader(io.StringIO(request.content))
        if not reader.fieldnames:
            raise ValueError("CSV requires a header row")
        return [{key: (value if value not in ("", None) else None)
                 for key, value in row.items()} for row in reader]
    payload = json.loads(request.content)
    if isinstance(payload, dict) and isinstance(payload.get("records"), list):
        return payload["records"]
    return payload if isinstance(payload, list) else [payload]


def _raster_records(request: ValidationRequest) -> list[dict[str, Any]]:
    payload = json.loads(request.content)
    return payload if isinstance(payload, list) else [payload]


def _gps_metadata(request: ValidationRequest, properties: dict[str, Any] | None = None) -> dict[str, Any]:
    allowed = {"track_id", "source", "horizontal_accuracy_m", "vertical_accuracy_m", "crs", "vertical_datum"}
    combined = {**(request.metadata or {}), **(properties or {})}
    return {key: value for key, value in combined.items() if key in allowed}


def _gpx_points(request: ValidationRequest) -> list[dict[str, Any]]:
    if "<!DOCTYPE" in request.content.upper() or "<!ENTITY" in request.content.upper():
        raise ValueError("DOCTYPE and ENTITY declarations are not accepted")
    root = ET.fromstring(request.content)
    metadata = _gps_metadata(request)
    points = []
    for index, node in enumerate(root.findall(".//{*}trkpt"), 1):
        ele = node.findtext("{*}ele")
        timestamp = node.findtext("{*}time")
        if ele is None or timestamp is None:
            raise ValueError(f"GPX track point {index} requires ele and time")
        points.append({
            **metadata,
            "latitude": node.attrib.get("lat"),
            "longitude": node.attrib.get("lon"),
            "elevation_m": ele,
            "time": timestamp,
            "track_id": metadata.get("track_id") or Path(request.filename).stem,
        })
    if not points:
        raise ValueError("GPX contains no trkpt records")
    return points


def _geojson_points(request: ValidationRequest) -> list[dict[str, Any]]:
    payload = json.loads(request.content)
    if not isinstance(payload, dict):
        raise ValueError("GeoJSON root must be an object")
    if payload.get("type") == "FeatureCollection":
        features = payload.get("features", [])
    elif payload.get("type") == "Feature":
        features = [payload]
    else:
        raise ValueError("GeoJSON must be a Feature or FeatureCollection")
    points = []
    for feature_index, feature in enumerate(features, 1):
        if not isinstance(feature, dict):
            raise ValueError(f"Feature {feature_index} must be an object")
        geometry = feature.get("geometry") or {}
        if not isinstance(geometry, dict):
            raise ValueError(f"Feature {feature_index} geometry must be an object")
        if geometry.get("type") not in ("LineString", "MultiLineString"):
            raise ValueError(f"Feature {feature_index} must contain LineString or MultiLineString")
        coordinates = geometry.get("coordinates") or []
        if geometry.get("type") == "MultiLineString":
            coordinates = [point for line in coordinates for point in line]
        properties = feature.get("properties") or {}
        metadata = _gps_metadata(request, properties)
        times = properties.get("times") or properties.get("timestamps") or (request.metadata or {}).get("times") or []
        if len(times) != len(coordinates):
            raise ValueError(f"Feature {feature_index}: times must match coordinate count")
        for position, timestamp in zip(coordinates, times):
            if len(position) < 3:
                raise ValueError("GeoJSON positions require [longitude, latitude, elevation]")
            points.append({
                **metadata, "longitude": position[0], "latitude": position[1],
                "elevation_m": position[2], "time": timestamp,
                "track_id": metadata.get("track_id") or f"{Path(request.filename).stem}-{feature_index}",
            })
    if not points:
        raise ValueError("GeoJSON contains no track positions")
    return points


def validate_upload(request: ValidationRequest) -> dict[str, Any]:
    """Validate metadata/content against existing schemas; never write files or DB rows."""
    if len(request.content) > MAX_CONTENT_CHARS:
        return {"status": "rejected", "record_count": 0, "accepted": 0, "rejected": 1,
                "errors": [{"record": 1, "errors": [{"field": "file", "message": "File exceeds 5 MB text limit"}]}]}
    try:
        if request.kind in ("snow_csv", "snow_json"):
            result = _validate_records(_snow_records(request), StationObservation)
        elif request.kind == "raster_metadata":
            result = _validate_records(_raster_records(request), RasterAssetMetadata)
        elif request.kind == "gpx":
            result = _validate_records(_gpx_points(request), GPSPoint)
        else:
            result = _validate_records(_geojson_points(request), GPSPoint)
    except (ValueError, json.JSONDecodeError, ET.ParseError) as exc:
        result = {"status": "rejected", "record_count": 0, "accepted": 0, "rejected": 1,
                  "errors": [_error(1, exc)]}
    result.update({
        "filename": request.filename,
        "kind": request.kind,
        "persisted": False,
        "validation_scope": "schema_and_metadata_only",
        "notice": "No se ha guardado ni incorporado ningún dato. La validación no inspecciona píxeles, calibra sensores ni acredita mediciones de campo.",
    })
    return result


@router.post("/validate")
def validate_phase5_upload(request: ValidationRequest):
    return validate_upload(request)


def _gps_csv_points(request: ValidationRequest) -> list[dict[str, Any]]:
    reader = csv.DictReader(io.StringIO(request.content))
    required = {"latitude", "longitude", "elevation_m", "time"}
    if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
        raise ValueError("GPS CSV requires latitude, longitude, elevation_m and time columns")
    metadata = _gps_metadata(request)
    points = []
    for index, row in enumerate(reader, 1):
        points.append({
            **metadata,
            "latitude": row.get("latitude"),
            "longitude": row.get("longitude"),
            "elevation_m": row.get("elevation_m"),
            "time": row.get("time"),
            "track_id": row.get("track_id") or metadata.get("track_id") or Path(request.filename).stem,
            "source": row.get("source") or metadata.get("source"),
            "horizontal_accuracy_m": row.get("horizontal_accuracy_m") or metadata.get("horizontal_accuracy_m"),
            "vertical_accuracy_m": row.get("vertical_accuracy_m") or metadata.get("vertical_accuracy_m"),
            "vertical_datum": row.get("vertical_datum") or metadata.get("vertical_datum"),
        })
    if not points:
        raise ValueError("GPS CSV contains no records")
    return points


def _haversine_m(a: GPSPoint, b: GPSPoint) -> float:
    from math import asin, cos, radians, sin, sqrt
    radius = 6371008.8
    lat1, lat2 = radians(a.latitude), radians(b.latitude)
    dlat = lat2 - lat1
    dlon = radians(b.longitude - a.longitude)
    value = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    return 2 * radius * asin(min(1.0, sqrt(value)))


def _track_result(points: list[dict[str, Any]], filename: str, kind: str) -> dict[str, Any]:
    validated = [GPSPoint.model_validate(point) for point in points]
    if len(validated) < 2:
        raise ValueError("A track requires at least two valid positions")
    for previous, current in zip(validated, validated[1:]):
        if current.time <= previous.time:
            raise ValueError("Track timestamps must be strictly increasing")
    distances = [_haversine_m(a, b) for a, b in zip(validated, validated[1:])]
    ascent = sum(max(0.0, b.elevation_m - a.elevation_m) for a, b in zip(validated, validated[1:]))
    descent = sum(max(0.0, a.elevation_m - b.elevation_m) for a, b in zip(validated, validated[1:]))
    horizontal = sum(distances)
    delta = validated[-1].elevation_m - validated[0].elevation_m
    grade = (delta / horizontal * 100.0) if horizontal > 0 else None
    coordinates = [[point.longitude, point.latitude, point.elevation_m] for point in validated]
    return {
        "status": "valid",
        "filename": filename,
        "kind": kind,
        "record_count": len(validated),
        "accepted": len(validated),
        "rejected": 0,
        "geometry_status": "submitted_track_schema_validated_not_source_authenticated",
        "geometry": {"type": "LineString", "coordinates": coordinates},
        "metrics": {
            "horizontal_length_m": round(horizontal, 2),
            "ascent_m": round(ascent, 2),
            "descent_m": round(descent, 2),
            "net_elevation_change_m": round(delta, 2),
            "mean_net_grade_percent": round(grade, 3) if grade is not None else None,
            "grade_source": "submitted_GNSS_elevation_only",
            "vertical_datum": validated[0].vertical_datum,
            "point_count": len(validated),
        },
        "timestamps_utc": [point.time.isoformat() for point in validated],
        "provenance": "USER_SUBMITTED_GNSS_TRACE",
        "persisted": False,
        "notice": "La geometría procede del fichero enviado y ha superado validación de esquema; no se ha autenticado el dispositivo ni contrastado con control geodésico. Las cotas y pendientes proceden del GNSS, no de un DEM.",
    }


@geo_router.post("/validate-track")
def validate_geospatial_track(request: ValidationRequest):
    """Validate GPX, GeoJSON or CSV track and derive geometry metrics; no persistence."""
    if request.kind not in ("gpx", "geojson", "gps_csv"):
        raise ValueError("kind must be gpx, geojson or gps_csv")
    if len(request.content) > MAX_CONTENT_CHARS:
        return {"status": "rejected", "persisted": False, "errors": [{"field": "file", "message": "File exceeds 5 MB text limit"}]}
    try:
        if request.kind == "gpx":
            points = _gpx_points(request)
        elif request.kind == "geojson":
            points = _geojson_points(request)
        else:
            points = _gps_csv_points(request)
        return _track_result(points, request.filename, request.kind)
    except (ValueError, ValidationError, TypeError, json.JSONDecodeError, ET.ParseError) as exc:
        return {"status": "rejected", "filename": request.filename, "kind": request.kind,
                "persisted": False, "errors": [_error(1, exc)]}


@geo_router.get("/sources")
def geospatial_sources():
    return {
        "dem": {"provider": "CNIG/IGN", "catalogue": "https://centrodedescargas.cnig.es/CentroDescargas/modelos-digitales-elevaciones",
                "available_products": ["MDT02_COG_2m", "MDT50cm_COG"], "status": "catalogue_available_pixels_not_loaded"},
        "sentinel": {"provider": "Copernicus Data Space Ecosystem", "stac": "https://stac.dataspace.copernicus.eu/v1/",
                     "status": "catalogue_available_products_not_loaded"},
        "basemap": {"provider": "OpenStreetMap", "tiles": "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",
                    "status": "community_basemap_not_piste_track_verification"},
        "gps": {"status": "awaiting_user_or_station_track"},
        "raster_processing": {"status": "metadata_validation_only_pixels_not_processed"},
        "field_calibration": {"status": "absent_not_verified"},
    }
