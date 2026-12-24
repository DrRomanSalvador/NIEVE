import asyncio

from app import main


def test_fusion_source_without_explicit_status_is_not_available():
    payload = {"stations": []}

    result = asyncio.run(
        main._fusion_source("AEMET_OPEN_DATA_STATION_INVENTORY", lambda: payload)
    )

    assert result["status"] == "MISSING_STATUS"
    assert result["payload"] == payload
    assert result["quality_assessment"]["technical_status"] == "MISSING_STATUS"
    assert result["quality_assessment"]["decision_grade"] is False
    assert result["quality_assessment"]["use"] == "CONTEXT_ONLY"


def test_available_evidence_is_not_automatically_decision_grade():
    payload = {"status": "AVAILABLE", "snow_cover_fraction": 0.6}

    result = asyncio.run(
        main._fusion_source("COPERNICUS_SENTINEL2_PROCESSED_SNOW_COVER", lambda: payload)
    )

    assert result["status"] == "AVAILABLE"
    assert result["quality_assessment"]["decision_grade"] is False
    assert result["quality_assessment"]["use"] == "CONTEXT_ONLY"
    assert "independent validation" in result["quality_assessment"]["reason"]
