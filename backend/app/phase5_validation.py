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
MAX_CONTENT_CHARS = 5_000_000


class ValidationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["gpx", "geojson", "snow_csv", "snow_json", "raster_metadata"]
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
