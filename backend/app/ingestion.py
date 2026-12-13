"""Provenance contract for public snow and weather observations.

Aramon has a live read-only sector-depth adapter. Infonieve is registered for
future historical backfill; normalized observations are not yet persisted.
"""
from datetime import datetime
from typing import Literal, Protocol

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
    """One immutable, provenance-bearing observation or operator status record."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_family: SourceFamily
    source_id: str = Field(min_length=1, max_length=120)
    source_record_id: str = Field(min_length=1, max_length=200)
    resort: ResortId
    variable: Variable
    value: float | str | bool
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
        if isinstance(value, float):
            import math
            if not math.isfinite(value):
                raise ValueError("numeric observation must be finite")
        return value


class ObservationAdapter(Protocol):
    """Provider adapters must normalize records; implementations are not yet shipped."""

    source_family: SourceFamily

    async def fetch(self, *, since: datetime) -> list[NormalizedObservation]:
        """Return source-attributed records; never silently coerce missing values."""
        ...
