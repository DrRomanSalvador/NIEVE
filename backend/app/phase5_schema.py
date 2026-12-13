"""Strict input contract for station-supplied snow observations; no imputation."""
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

class StationObservation(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    observation_id: str = Field(min_length=1)
    piste_id: str = Field(min_length=1)
    sample_site_id: str = Field(min_length=1)
    observed_at: datetime
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    snow_depth_cm: Optional[float] = Field(default=None, ge=0)
    snow_density_kg_m3: Optional[float] = Field(default=None, gt=0)
    liquid_water_content: Optional[float] = Field(default=None, ge=0, le=1)
    liquid_water_content_unit: Optional[str] = None
    measurement_method: str = Field(min_length=1)
    quality_flag: str
    operator_or_source: str = Field(min_length=1)

    @field_validator("observed_at")
    @classmethod
    def timestamp_must_have_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("observed_at must include an explicit timezone")
        return value

    @model_validator(mode="after")
    def require_measured_value_and_unit(self):
        if all(getattr(self, name) is None for name in
               ("snow_depth_cm", "snow_density_kg_m3", "liquid_water_content")):
            raise ValueError("at least one measured snow variable is required")
        if self.liquid_water_content is not None and self.liquid_water_content_unit != "m3/m3":
            raise ValueError("liquid_water_content_unit must be m3/m3; convert explicitly before ingestion")
        if self.quality_flag not in {"accepted", "suspect", "rejected", "unchecked"}:
            raise ValueError("invalid quality_flag")
        return self
