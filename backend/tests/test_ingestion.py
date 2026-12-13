from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.ingestion import NormalizedObservation


def _record(**overrides):
    data = {
        "source_family": "aemet",
        "source_id": "aemet-opendata",
        "source_record_id": "station-0001:2026-12-13T10:00Z",
        "resort": "formigal",
        "variable": "air_temperature",
        "value": -2.5,
        "unit": "degC",
        "observed_at": datetime(2026, 12, 13, 10, tzinfo=timezone.utc),
        "valid_at": None,
        "ingested_at": datetime(2026, 12, 13, 10, 5, tzinfo=timezone.utc),
        "quality_flag": "unchecked",
        "license_or_terms": "Pending source-specific terms review",
        "payload_sha256": "a" * 64,
    }
    data.update(overrides)
    return data


def test_normalized_observation_preserves_provenance_and_is_immutable():
    item = NormalizedObservation.model_validate(_record())
    assert item.source_family == "aemet"
    assert item.resort == "formigal"
    assert item.quality_flag == "unchecked"
    with pytest.raises(ValidationError):
        item.value = 4


def test_observation_rejects_naive_timestamps():
    with pytest.raises(ValidationError, match="timezone-aware"):
        NormalizedObservation.model_validate(
            _record(observed_at=datetime(2026, 12, 13, 10))
        )


def test_observation_rejects_unknown_resorts_and_sources():
    with pytest.raises(ValidationError):
        NormalizedObservation.model_validate(_record(resort="astun"))
    with pytest.raises(ValidationError):
        NormalizedObservation.model_validate(_record(source_family="unknown"))


def test_observation_rejects_non_finite_numeric_values():
    with pytest.raises(ValidationError, match="finite"):
        NormalizedObservation.model_validate(_record(value=float("nan")))


def test_observation_requires_source_record_and_payload_fingerprint():
    with pytest.raises(ValidationError):
        NormalizedObservation.model_validate(_record(source_record_id=""))
    with pytest.raises(ValidationError):
        NormalizedObservation.model_validate(_record(payload_sha256="not-a-hash"))
