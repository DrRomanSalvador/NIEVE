"""Provenance contract and normalizer for public weather/snow data."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import math
from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, field_validator

ResortId = Literal["formigal", "panticosa"]
SourceFamily = Literal["aramon", "infonieve", "aemet", "saih", "open_meteo", "manual"]
Variable = Literal[
    "snow_depth", "snow_water_equivalent", "air_temperature",
    "precipitation", "rain", "snowfall", "wind_speed",
    "piste_open_status", "lift_open_status",
]
QualityFlag = Literal["unchecked", "accepted", "suspect", "rejected"]


class NormalizedObservation(BaseModel):
    """Immutable provenance-bearing observation or forecast record."""
    model_config = ConfigDict(extra="forbid", frozen=True)

    source_family: SourceFamily
    source_id: str = Field(min_length=1, max_length=120)
    source_record_id: str = Field(min_length=1, max_length=200)
    resort: ResortId
    variable: Variable
    value: Any
    unit: str = Field(min_length=1, max_length=32)
    observed_at: datetime
    valid_at: datetime | None = None
    ingested_at: datetime
    quality_flag: QualityFlag = "unchecked"
    license_or_terms: str = Field(min_length=1, max_length=500)
    payload_sha256: str = Field(pattern=r"^[a-fA-F0-9]{64}$")

    @field_validator("observed_at", "valid_at", "ingested_at")
    @classmethod
    def require_timezone(cls, value):
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("timestamps must be timezone-aware")
        return value

    @field_validator("value")
    @classmethod
    def require_finite_numeric(cls, value):
        def check(item):
            if isinstance(item, bool):
                return
            if isinstance(item, (int, float)) and not math.isfinite(float(item)):
                raise ValueError("numeric observation must be finite")
            if isinstance(item, dict):
                for nested in item.values():
                    check(nested)
            if isinstance(item, list):
                for nested in item:
                    check(nested)
        check(value)
        return value


class ObservationAdapter(Protocol):
    source_family: SourceFamily

    async def fetch(self, *, since: datetime) -> list[NormalizedObservation]:
        """Return source-attributed records; never coerce missing values."""
        ...


def build_normalized_observations(resort: ResortId, weather_bundle: dict, snow_report: dict) -> list[dict]:
    """Normalize real provider forecasts and fresh Aramon sector observations only."""
    weather_bundle = weather_bundle if isinstance(weather_bundle, dict) else {}
    snow_report = snow_report if isinstance(snow_report, dict) else {}
    metadata = weather_bundle.get("metadata") or {}
    fetched_at = metadata.get("fetched_at")
    weather_ingested_at = None
    if fetched_at:
        weather_ingested_at = datetime.fromisoformat(fetched_at)
        if weather_ingested_at.tzinfo is None:
            weather_ingested_at = weather_ingested_at.replace(tzinfo=timezone.utc)
    ingested_at = datetime.now(timezone.utc)
    records = []

    if weather_ingested_at is not None and metadata.get("source") == "open_meteo" and not metadata.get("synthetic"):
        fields = (
            ("air_temperature", "temperature_c", "degC"),
            ("precipitation", "precip_mm", "mm"),
            ("rain", "rain_mm", "mm"),
            ("snowfall", "snowfall_cm", "cm"),
            ("wind_speed", "wind_kmh", "km/h"),
        )
        for row in weather_bundle.get("data", []):
            valid_at = datetime.fromisoformat(row["time"].replace("Z", "+00:00"))
            if valid_at.tzinfo is None:
                valid_at = valid_at.replace(tzinfo=timezone.utc)
            for variable, key, unit in fields:
                value = row.get(key)
                if value is None or not math.isfinite(float(value)):
                    continue
                payload = json.dumps(
                    {"valid_at": row["time"], "variable": variable, "value": value},
                    sort_keys=True, separators=(",", ":"),
                ).encode("utf-8")
                item = NormalizedObservation(
                    source_family="open_meteo",
                    source_id=f"open-meteo:{resort}",
                    source_record_id=f"{row['time']}:{variable}",
                    resort=resort, variable=variable,
                    value={
                        "value": float(value), "kind": "forecast",
                        "is_live": bool(metadata.get("is_live")),
                        "stale": bool(metadata.get("stale")),
                    },
                    unit=unit, observed_at=ingested_at, valid_at=valid_at,
                    ingested_at=datetime.now(timezone.utc),
                    quality_flag="unchecked",
                    license_or_terms="Open-Meteo API; attribution and current reuse terms must be respected.",
                    payload_sha256=hashlib.sha256(payload).hexdigest(),
                )
                records.append(item.model_dump())

    if snow_report.get("freshness") == "fresh" and not snow_report.get("stale"):
        for sector_key, item in snow_report.get("observations", {}).items():
            if item.get("resort") != resort:
                continue
            observed_at = datetime.fromisoformat(item["observed_at"].replace("Z", "+00:00"))
            records.append(NormalizedObservation(
                source_family="aramon",
                source_id=item["source_id"],
                source_record_id=item["source_record_id"],
                resort=resort, variable="snow_depth",
                value={
                    "depth_min_cm": item["depth_min_cm"],
                    "depth_max_cm": item["depth_max_cm"],
                    "spatial_scope": "sector_report_not_individual_piste",
                    "sector_key": sector_key,
                    "kind": "observed",
                    "is_live": True,
                    "stale": False,
                },
                unit="cm", observed_at=observed_at, valid_at=None,
                ingested_at=datetime.now(timezone.utc),
                quality_flag="unchecked",
                license_or_terms="Public Aramon report; reuse terms not independently verified; source attribution retained.",
                payload_sha256=snow_report["payload_sha256"],
            ).model_dump())
    return records
