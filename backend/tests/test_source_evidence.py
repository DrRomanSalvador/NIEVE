from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from app import source_evidence


def _snapshot(payload, *, status="ONLINE", age_seconds=120):
    return {
        "status": status,
        "payload": payload,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "last_success_at": datetime.now(timezone.utc).isoformat(),
        "age_seconds": age_seconds,
        "source_url": "https://example.invalid/source",
    }


def test_aemet_station_values_are_exposed_as_point_evidence(monkeypatch):
    def fake_get(source, **kwargs):
        if source == "aemet_station_observations":
            return _snapshot({
                "status": "ONLINE",
                "stations": {
                    "formigal": {
                        "status": "AVAILABLE",
                        "station_id": "9445L",
                        "name": "Formigal-Sarrios",
                        "elevation_m": 1800,
                        "observations": [{
                            "observed_at": "2026-12-19T10:00:00+00:00",
                            "temperature_c": -2.0,
                            "precipitation_mm": 1.2,
                            "relative_humidity_pct": 80.0,
                        }],
                        "latest_observation": {
                            "observed_at": "2026-12-19T10:00:00+00:00",
                            "temperature_c": -2.0,
                            "precipitation_mm": 1.2,
                            "relative_humidity_pct": 80.0,
                        },
                    }
                },
            })
        return None

    monkeypatch.setattr(source_evidence.continuous_store, "get", fake_get)
    result = asyncio.run(source_evidence.load_source_evidence("formigal"))
    item = next(x for x in result["sources"] if x["id"] == "AEMET_STATION_OBSERVATIONS")
    assert item["status"] == "AVAILABLE"
    assert item["summary"]["station_id"] == "9445L"
    assert item["summary"]["latest_values"]["temperature_c"] == -2.0
    assert item["summary"]["measurement_support"].endswith("not piste-wide")
    assert item["numeric_model_input"] is False


def test_stale_snapshot_is_not_promoted_to_available(monkeypatch):
    def fake_get(source, **kwargs):
        if source == "aemet_station_observations":
            return _snapshot({
                "stations": {
                    "formigal": {
                        "status": "AVAILABLE",
                        "observations": [{"observed_at": "2026-12-01T10:00:00+00:00"}],
                        "latest_observation": {"observed_at": "2026-12-01T10:00:00+00:00"},
                    }
                }
            }, age_seconds=10_000)
        return None

    original_get = fake_get
    def stale_success_get(source, **kwargs):
        result = original_get(source, **kwargs)
        if result is not None:
            result["last_success_at"] = "2026-12-01T10:00:00+00:00"
        return result

    monkeypatch.setattr(source_evidence.continuous_store, "get", stale_success_get)
    result = asyncio.run(source_evidence.load_source_evidence("formigal"))
    item = next(x for x in result["sources"] if x["id"] == "AEMET_STATION_OBSERVATIONS")
    assert item["status"] == "STALE"


def test_ecmwf_metadata_is_not_misreported_as_numeric_forecast_input(monkeypatch):
    def fake_get(source, **kwargs):
        if source == "ecmwf_open_data":
            return _snapshot({
                "status": "AVAILABLE",
                "run_issued_at_utc": "2026-12-19T06:00:00+00:00",
                "models": ["ifs", "aifs", "ifs_ens"],
            })
        return None

    monkeypatch.setattr(source_evidence.continuous_store, "get", fake_get)
    result = asyncio.run(source_evidence.load_source_evidence("panticosa"))
    item = next(x for x in result["sources"] if x["id"] == "ECMWF_OPEN_DATA")
    assert item["status"] == "METADATA_ONLY"
    assert item["summary"]["numeric_forecast_values_in_snapshot"] is False
    assert item["numeric_model_input"] is False


def test_missing_source_remains_not_ingested_and_never_becomes_zero(monkeypatch):
    monkeypatch.setattr(source_evidence.continuous_store, "get", lambda source, **kwargs: None)
    result = asyncio.run(source_evidence.load_source_evidence("panticosa"))
    item = next(x for x in result["sources"] if x["id"] == "SAIH_EBRO_TELENIVOMETERS")
    assert item["status"] == "NOT_INGESTED"
    assert "summary" not in item
    assert result["pending_layers"]


def test_ecmwf_nwp_rows_persisted_separately_are_available_evidence_not_model_input(monkeypatch):
    def fake_get(source, **kwargs):
        if source == "ecmwf_open_data":
            return _snapshot({
                "status": "ready",
                "runs_count": 3,
                "values_count": 120,
                "latest_run_issued_at": "2026-12-19T12:00:00+00:00",
                "latest_valid_at": "2026-12-20T12:00:00+00:00",
                "age_seconds": 3600,
            }, status="ONLINE")
        return None

    monkeypatch.setattr(source_evidence.continuous_store, "get", fake_get)
    result = asyncio.run(source_evidence.load_source_evidence("formigal"))
    item = next(x for x in result["sources"] if x["id"] == "ECMWF_OPEN_DATA")

    assert item["status"] == "AVAILABLE"
    assert item["summary"]["persisted_runs_count"] == 3
    assert item["summary"]["persisted_values_count"] == 120
    assert item["summary"]["nwp_values_persisted_separately"] is True
    assert item["summary"]["numeric_forecast_values_in_snapshot"] is False
    assert item["numeric_model_input"] is False
