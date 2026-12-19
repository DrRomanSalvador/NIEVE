"""Schema-only tests. Values below are software fixtures, not field observations."""
from datetime import datetime, timezone
import pytest
from pydantic import ValidationError
from app.phase5_schema import StationObservation

def fixture_record():
    return {
        "observation_id": "fixture-only-1", "piste_id": "fixture-piste",
        "sample_site_id": "fixture-site", "observed_at": datetime(2026, 1, 1, tzinfo=timezone.utc),
        "latitude": 0.0, "longitude": 0.0, "snow_depth_cm": 1.0,
        "snow_density_kg_m3": None, "liquid_water_content": None,
        "liquid_water_content_unit": None, "measurement_method": "schema-fixture-not-a-measurement",
        "quality_flag": "unchecked", "operator_or_source": "test-fixture",
    }

def test_phase5_station_observation_schema_accepts_timezone_and_missing_values():
    record = StationObservation.model_validate(fixture_record())
    assert record.snow_depth_cm == 1.0
    assert record.snow_density_kg_m3 is None
    assert record.liquid_water_content is None

def test_phase5_station_observation_rejects_naive_timestamp():
    payload = fixture_record()
    payload["observed_at"] = datetime(2026, 1, 1)
    with pytest.raises(ValidationError):
        StationObservation.model_validate(payload)

def test_phase5_station_observation_requires_unit_for_liquid_water():
    payload = fixture_record()
    payload["liquid_water_content"] = 0.1
    payload["liquid_water_content_unit"] = "percent"
    with pytest.raises(ValidationError):
        StationObservation.model_validate(payload)
