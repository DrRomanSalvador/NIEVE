#!/usr/bin/env python3
"""Validate station CSV records; validation never imputes or fills missing observations."""
from __future__ import annotations
import csv, json, sys
from datetime import datetime
from pathlib import Path
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

class StationObservation(BaseModel):
    model_config = ConfigDict(extra="forbid")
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
        if self.liquid_water_content is not None and not self.liquid_water_content_unit:
            raise ValueError("liquid_water_content_unit is required when liquid_water_content is supplied")
        if self.quality_flag not in {"accepted", "suspect", "rejected", "unchecked"}:
            raise ValueError("invalid quality_flag")
        return self

def main() -> int:
    if len(sys.argv) != 2:
        print("usage: validate_station_observations.py observations.csv", file=sys.stderr)
        return 2
    path = Path(sys.argv[1])
    accepted, rejected = [], []
    with path.open(newline="", encoding="utf-8-sig") as handle:
        for line, row in enumerate(csv.DictReader(handle), start=2):
            payload = {key: (value if value != "" else None) for key, value in row.items()}
            for name in ("latitude", "longitude", "snow_depth_cm", "snow_density_kg_m3", "liquid_water_content"):
                if payload.get(name) is not None:
                    try:
                        payload[name] = float(payload[name])
                    except (TypeError, ValueError):
                        pass
            try:
                accepted.append(StationObservation.model_validate(payload).model_dump(mode="json"))
            except ValidationError as exc:
                rejected.append({"line": line, "errors": exc.errors(include_url=False)})
    print(json.dumps({"input": str(path), "accepted": len(accepted), "rejected": rejected}, ensure_ascii=False, indent=2))
    return 0 if not rejected else 1

if __name__ == "__main__":
    raise SystemExit(main())
