"""Validated metadata contracts for future GPS, DEM and satellite ingestion.

This module validates metadata only. It does not read raster pixels, reproject
files, infer snow properties, or promote uncalibrated remote sensing to field truth.
"""
from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class GPSPoint(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    elevation_m: float
    time: datetime
    track_id: str = Field(min_length=1, max_length=120)
    source: str = Field(min_length=1, max_length=200)
    horizontal_accuracy_m: float = Field(ge=0)
    vertical_accuracy_m: float = Field(ge=0)
    crs: Literal["EPSG:4326"] = "EPSG:4326"
    vertical_datum: str = Field(min_length=1, max_length=120)

    @field_validator("latitude", "longitude", "elevation_m", "horizontal_accuracy_m", "vertical_accuracy_m")
    @classmethod
    def finite_values(cls, value):
        if not math.isfinite(float(value)):
            raise ValueError("GPS numeric values must be finite")
        return value

    @field_validator("time")
    @classmethod
    def timezone_aware_utc(cls, value):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("GPS time must be timezone-aware")
        return value.astimezone(timezone.utc)


class RasterAssetMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    asset_type: Literal["dem", "sentinel1", "sentinel2"]
    product_id: str = Field(min_length=1, max_length=200)
    processing_level: str = Field(min_length=1, max_length=80)
    acquired_at: datetime
    crs: str = Field(pattern=r"^(EPSG:\d{4,6}|[A-Z0-9_]+:[A-Z0-9_.-]+)$")
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    resolution_x_m: float = Field(gt=0)
    resolution_y_m: float = Field(gt=0)
    geotransform: tuple[float, float, float, float, float, float]
    nodata: float | int | None
    nodata_mask_applied: bool
    units: str = Field(min_length=1, max_length=40)
    valid_pixel_fraction: float = Field(ge=0, le=1)
    vertical_datum: str | None = None
    cloud_shadow_mask_applied: bool | None = None
    cloud_fraction: float | None = Field(default=None, ge=0, le=1)
    polarizations: tuple[Literal["VV", "VH"], ...] = ()
    orbit_direction: Literal["ascending", "descending"] | None = None
    incidence_angle_deg: float | None = Field(default=None, ge=0, le=90)

    @field_validator("acquired_at")
    @classmethod
    def acquisition_timezone_aware(cls, value):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("acquisition time must be timezone-aware")
        return value.astimezone(timezone.utc)

    @field_validator("resolution_x_m", "resolution_y_m", "valid_pixel_fraction", "cloud_fraction", "incidence_angle_deg")
    @classmethod
    def finite_metadata(cls, value):
        if value is not None and not math.isfinite(float(value)):
            raise ValueError("raster metadata values must be finite")
        return value

    @field_validator("geotransform")
    @classmethod
    def finite_geotransform(cls, value):
        if len(value) != 6 or any(not math.isfinite(float(item)) for item in value):
            raise ValueError("geotransform must contain six finite values")
        return value

    @model_validator(mode="after")
    def require_sensor_specific_metadata(self):
        if self.nodata_mask_applied is not True:
            raise ValueError("raster requires an applied NoData mask")
        if self.asset_type == "dem" and not self.vertical_datum:
            raise ValueError("DEM requires a declared vertical datum")
        if self.asset_type == "sentinel2":
            if self.cloud_shadow_mask_applied is not True or self.cloud_fraction is None:
                raise ValueError("Sentinel-2 requires cloud/shadow mask status and cloud fraction")
        if self.asset_type == "sentinel1":
            if not self.polarizations or not self.orbit_direction or self.incidence_angle_deg is None:
                raise ValueError("Sentinel-1 requires polarization, orbit direction and incidence angle")
        return self

    def admission_status(self) -> str:
        return "metadata_validated_pixels_not_inspected_or_calibrated"


GEOMETRY_SOURCE_VALUES = (
    "OFICIAL_ESTACION", "OSM", "DIGITALIZADA_ORTOFOTO",
    "DIGITALIZADA_PLANO_OFICIAL", "BORRADOR_ALGORITMICO",
)
GEOMETRY_STATUS_VALUES = (
    "STATION_OFFICIAL", "OSM_COMMUNITY", "DIGITIZED_REVIEWED", "DIGITIZED_UNREVIEWED",
)
CLIENT_VISIBLE_GEOMETRY_STATUSES = frozenset({
    "OSM_COMMUNITY", "STATION_OFFICIAL", "DIGITIZED_REVIEWED",
})


class PisteGeometryMetadata(BaseModel):
    """Provenance and client-visibility contract for a piste geometry."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    geometry_source: Literal[
        "OFICIAL_ESTACION", "OSM", "DIGITALIZADA_ORTOFOTO",
        "DIGITALIZADA_PLANO_OFICIAL", "BORRADOR_ALGORITMICO",
    ]
    geometry_status: Literal[
        "STATION_OFFICIAL", "OSM_COMMUNITY", "DIGITIZED_REVIEWED", "DIGITIZED_UNREVIEWED",
    ]
    license: str = Field(min_length=1, max_length=200)
    attribution: str = Field(min_length=1, max_length=500)
    fetched_at: datetime
    sha256: str = Field(pattern=r"^[a-fA-F0-9]{64}$")
    method: str = Field(min_length=1, max_length=1000)
    positional_accuracy_m: float | None = Field(default=None, ge=0)
    reviewer: str | None = Field(default=None, max_length=200)
    reviewed_at: datetime | None = None

    @field_validator("fetched_at", "reviewed_at")
    @classmethod
    def geometry_timestamps_utc(cls, value):
        if value is not None:
            if value.tzinfo is None or value.utcoffset() is None:
                raise ValueError("geometry timestamps must be timezone-aware")
            return value.astimezone(timezone.utc)
        return value

    @field_validator("positional_accuracy_m")
    @classmethod
    def finite_positional_accuracy(cls, value):
        if value is not None and not math.isfinite(float(value)):
            raise ValueError("positional accuracy must be finite")
        return value

    @model_validator(mode="after")
    def enforce_source_status_pairing(self):
        allowed = {
            "OFICIAL_ESTACION": {"STATION_OFFICIAL"},
            "OSM": {"OSM_COMMUNITY"},
            "DIGITALIZADA_ORTOFOTO": {"DIGITIZED_REVIEWED", "DIGITIZED_UNREVIEWED"},
            "DIGITALIZADA_PLANO_OFICIAL": {"DIGITIZED_REVIEWED", "DIGITIZED_UNREVIEWED"},
            "BORRADOR_ALGORITMICO": {"DIGITIZED_UNREVIEWED"},
        }
        if self.geometry_status not in allowed[self.geometry_source]:
            raise ValueError("geometry source/status combination is not permitted")
        if self.geometry_status == "OSM_COMMUNITY":
            if self.license != "ODbL-1.0" or "OpenStreetMap" not in self.attribution:
                raise ValueError("OSM community geometry requires ODbL-1.0 and OpenStreetMap attribution")
        if self.geometry_status == "DIGITIZED_REVIEWED":
            if not self.reviewer or self.reviewed_at is None:
                raise ValueError("reviewed geometry requires reviewer and reviewed_at")
        return self

    @property
    def client_visible(self) -> bool:
        return self.geometry_status in CLIENT_VISIBLE_GEOMETRY_STATUSES


def client_visible_geometry_records(records):
    """Fail closed: only the three explicitly admitted statuses are exposed."""
    visible = []
    for record in records:
        metadata = record if isinstance(record, PisteGeometryMetadata) else PisteGeometryMetadata.model_validate(record)
        if metadata.client_visible:
            visible.append(record)
    return visible
