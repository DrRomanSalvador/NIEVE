from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.ingestion import NormalizedObservation
from app.snow_observations import parse_aramon_report, sector_observation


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



def test_aramon_parser_extracts_only_fresh_explicit_sector_depth_ranges():
    html = """
    <html><body>
      <h1>Parte de nieve diario</h1>
      <p>Emitido a las 09:00 h del 13 de diciembre de 2026</p>
      <section><h2>Anayet</h2><p>Espesor de la nieve 20 / 45</p></section>
      <section><h2>Portalet</h2><p>Espesor de la nieve 15 / 35</p></section>
      <section><h2>Petrosos</h2><p>Espesor de la nieve 10 / 25</p></section>
      <section><h2>Sabocos</h2><p>Espesor de la nieve 18 / 40</p></section>
    </body></html>
    """
    now = datetime(2026, 12, 13, 10, tzinfo=timezone.utc)
    report = parse_aramon_report(html, now=now)
    assert report["freshness"] == "fresh"
    assert report["status"] == "fresh_sector_depth_observations"
    assert report["observations"]["anayet"]["depth_min_cm"] == 20
    assert report["observations"]["portalet"]["depth_max_cm"] == 35
    assert report["observations"]["petrosos"]["resort"] == "panticosa"
    assert sector_observation(report, "formigal", "Anayet")["depth_min_cm"] == 20
    assert sector_observation(report, "panticosa", "Petrosos")["depth_min_cm"] == 10
    assert sector_observation(report, "formigal", "Izas–Sarrios") is None


def test_aramon_parser_rejects_stale_report_and_does_not_emit_observations():
    html = """
    <p>Emitido a las 12:54 h del 3 de diciembre de 2026</p>
    <h2>Anayet</h2><p>Espesor de la nieve 10 / 25</p>
    """
    report = parse_aramon_report(html, now=datetime(2026, 12, 13, 10, tzinfo=timezone.utc))
    assert report["freshness"] == "stale"
    assert report["observations"] == {}


def test_aramon_parser_does_not_infer_depth_from_unlabelled_numbers_or_status():
    html = """
    <p>Emitido a las 09:00 h del 13 de diciembre de 2026</p>
    <h2>Anayet</h2><p>Pistas 5 / 29. Remontes 4 / 6. Estación cerrada.</p>
    """
    report = parse_aramon_report(html, now=datetime(2026, 12, 13, 10, tzinfo=timezone.utc))
    assert report["station_closed"] is True
    assert report["observations"] == {}
    assert report["status"] == "fresh_report_without_usable_sector_depths"


def test_aramon_parser_rejects_unscoped_depth_values():
    html = """
    <p>Emitido a las 09:00 h del 13 de diciembre de 2026</p>
    <p>Espesor de la nieve 10 / 25</p>
    """
    report = parse_aramon_report(html, now=datetime(2026, 12, 13, 10, tzinfo=timezone.utc))
    assert report["observations"] == {}



def test_api_exposes_observation_freshness_and_infonieve_pending_status(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main

    async def fake_report():
        return {
            "provider": "aramon",
            "status": "fresh_sector_depth_observations",
            "freshness": "fresh",
            "observations": {
                "anayet": {
                    "resort": "formigal", "sector": "Anayet",
                    "depth_min_cm": 20, "depth_max_cm": 40,
                    "observed_at": "2026-12-13T08:00:00+00:00",
                }
            },
        }

    monkeypatch.setattr(main, "fetch_aramon_report", fake_report)
    client = TestClient(main.app)
    latest = client.get("/api/observations/snow/latest")
    assert latest.status_code == 200
    assert latest.json()["observations"]["anayet"]["depth_min_cm"] == 20
    sources = client.get("/api/sources").json()
    assert sources["aramon_snow_report"]["status"] == "implemented_live_fetch_parser_fail_closed"
    assert sources["infonieve_history"]["status"] == "catalogued_not_ingested"



def test_aramon_parser_rejects_duplicate_sector_ranges_as_ambiguous():
    html = """
    <p>Emitido a las 09:00 h del 13 de diciembre de 2026</p>
    <h2>Anayet</h2>
    <p>Espesor de la nieve 10 / 25</p>
    <p>Espesor de la nieve 20 / 40</p>
    """
    report = parse_aramon_report(html, now=datetime(2026, 12, 13, 10, tzinfo=timezone.utc))
    assert "anayet" not in report["observations"]


def test_aramon_parser_ignores_script_embedded_depth_values():
    html = """
    <p>Emitido a las 09:00 h del 13 de diciembre de 2026</p>
    <h2>Anayet</h2>
    <script>Espesor de la nieve 10 / 25</script>
    """
    report = parse_aramon_report(html, now=datetime(2026, 12, 13, 10, tzinfo=timezone.utc))
    assert report["observations"] == {}



def test_fresh_aramon_observations_are_normalized_without_weather_metadata():
    from app.ingestion import build_normalized_observations

    report = {
        "freshness": "fresh",
        "stale": False,
        "payload_sha256": "b" * 64,
        "observations": {
            "anayet": {
                "resort": "formigal",
                "source_id": "aramon_public_daily_snow_report",
                "source_record_id": "2026-12-22T08:00:00+00:00:anayet",
                "observed_at": "2026-12-22T08:00:00+00:00",
                "depth_min_cm": 20,
                "depth_max_cm": 40,
            }
        },
    }

    records = build_normalized_observations("formigal", {}, report)

    assert len(records) == 1
    assert records[0]["source_family"] == "aramon"
    assert records[0]["variable"] == "snow_depth"
    assert records[0]["value"]["spatial_scope"] == "sector_report_not_individual_piste"
    assert records[0]["observed_at"] == datetime(2026, 12, 22, 8, tzinfo=timezone.utc)
    assert records[0]["ingested_at"].tzinfo is not None


def test_stale_aramon_observations_are_not_normalized_without_weather_metadata():
    from app.ingestion import build_normalized_observations

    report = {
        "freshness": "stale",
        "stale": True,
        "payload_sha256": "b" * 64,
        "observations": {
            "anayet": {
                "resort": "formigal",
                "source_id": "aramon_public_daily_snow_report",
                "source_record_id": "stale:anayet",
                "observed_at": "2026-12-01T08:00:00+00:00",
                "depth_min_cm": 20,
                "depth_max_cm": 40,
            }
        },
    }

    assert build_normalized_observations("formigal", {}, report) == []


def test_weather_forecast_uses_provider_fetch_time_not_processing_time():
    from app.ingestion import build_normalized_observations

    bundle = {
        "metadata": {
            "source": "open_meteo",
            "fetched_at": "2026-12-22T08:30:00+00:00",
            "is_live": True,
            "stale": False,
        },
        "data": [{
            "time": "2026-12-22T09:00:00Z",
            "temperature_c": -3.0,
        }],
    }

    records = build_normalized_observations("formigal", bundle, {})

    assert len(records) == 1
    assert records[0]["observed_at"] == datetime(2026, 12, 22, 8, 30, tzinfo=timezone.utc)
    assert records[0]["valid_at"] == datetime(2026, 12, 22, 9, 0, tzinfo=timezone.utc)
    assert records[0]["ingested_at"].tzinfo is not None
