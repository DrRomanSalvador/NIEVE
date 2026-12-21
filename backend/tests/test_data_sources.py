import asyncio
import json
from datetime import datetime, timedelta, timezone

import pytest

from app import weather, snow_observations
from app.ingestion import build_normalized_observations


def _open_meteo_payload():
    start = datetime(2026, 12, 13, tzinfo=timezone.utc)
    times = [(start + timedelta(hours=hour)).strftime("%Y-%m-%dT%H:%M") for hour in range(336)]
    return {"hourly": {
        "time": times,
        "temperature_2m": [-3.0] * 336,
        "precipitation": [1.0] * 336,
        "rain": [0.0] * 336,
        "snowfall": [1.0] * 336,
        "wind_speed_10m": [15.0] * 336,
        "shortwave_radiation": [0.0] * 336,
    }}


def test_weather_live_provider_is_explicitly_forecast_and_cached(monkeypatch):
    class Response:
        def __init__(self): self.content = json.dumps(_open_meteo_payload()).encode('utf-8')
        def raise_for_status(self): pass
        def json(self): return _open_meteo_payload()
    requests = {}
    class Client:
        def __init__(self, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def get(self, url, params=None, **kwargs):
            requests["url"] = url
            requests["params"] = params
            return Response()
    monkeypatch.setattr(weather.httpx, "AsyncClient", Client)
    monkeypatch.setenv("OPEN_METEO_API_KEY", "test-commercial-key")
    monkeypatch.delenv("OPEN_METEO_BASE_URL", raising=False)
    weather._cache.clear()
    result = asyncio.run(weather.forecast_bundle(42.77, -0.36, "open_meteo"))
    assert len(result["data"]) == 336
    assert result["metadata"]["source"] == "open_meteo"
    assert result["metadata"]["data_type"] == "forecast"
    assert result["metadata"]["is_live"] is True
    assert result["metadata"]["synthetic"] is False
    assert requests["url"] == "https://customer-api.open-meteo.com/v1/forecast"
    assert requests["params"]["apikey"] == "test-commercial-key"
    cached = asyncio.run(weather.forecast_bundle(42.77, -0.36, "open_meteo"))
    assert cached["metadata"]["served_from_cache"] is True


def test_weather_provider_failure_fails_closed_without_stale_real_cache(monkeypatch):
    class Client:
        def __init__(self, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def get(self, *args, **kwargs): raise TimeoutError()
    monkeypatch.setattr(weather.httpx, "AsyncClient", Client)
    monkeypatch.setenv("OPEN_METEO_API_KEY", "test-commercial-key")
    monkeypatch.delenv("OPEN_METEO_BASE_URL", raising=False)
    weather._cache.clear()
    with pytest.raises(RuntimeError, match="commercial_weather_unavailable:TimeoutError"):
        asyncio.run(weather.forecast_bundle(1.0, 2.0, "open_meteo"))



def test_open_meteo_without_commercial_key_fails_closed(monkeypatch):
    class Client:
        def __init__(self, **kwargs):
            raise AssertionError("provider must not be called without a commercial key")
    monkeypatch.setattr(weather.httpx, "AsyncClient", Client)
    monkeypatch.delenv("OPEN_METEO_API_KEY", raising=False)
    monkeypatch.delenv("OPEN_METEO_BASE_URL", raising=False)
    weather._cache.clear()
    with pytest.raises(RuntimeError, match="commercial_api_key_not_configured"):
        asyncio.run(weather.forecast_bundle(42.77, -0.36, "open_meteo"))


def test_open_meteo_free_endpoint_is_rejected_even_with_key(monkeypatch):
    class Client:
        def __init__(self, **kwargs):
            raise AssertionError("free endpoint must not be called for commercial mode")
    monkeypatch.setattr(weather.httpx, "AsyncClient", Client)
    monkeypatch.setenv("OPEN_METEO_API_KEY", "test-commercial-key")
    monkeypatch.setenv("OPEN_METEO_BASE_URL", "https://api.open-meteo.com/v1/forecast")
    weather._cache.clear()
    with pytest.raises(RuntimeError, match="commercial_endpoint_required"):
        asyncio.run(weather.forecast_bundle(42.77, -0.36, "open_meteo"))


def test_normalizer_persists_only_real_forecasts_and_fresh_sector_reports():
    rows = _open_meteo_payload()["hourly"]
    data = [{
        "time": rows["time"][0], "temperature_c": -3.0, "precip_mm": 1.0,
        "rain_mm": 0.0, "snowfall_cm": 1.0, "wind_kmh": 15.0,
        "radiation_wm2": 0.0,
    }]
    bundle = {"data": data, "metadata": {
        "source": "open_meteo", "fetched_at": "2026-12-13T10:00:00+00:00",
        "is_live": True, "synthetic": False, "stale": False,
    }}
    snow = {
        "freshness": "fresh", "stale": False, "payload_sha256": "a" * 64,
        "observations": {"anayet": {
            "resort": "formigal", "source_id": "aramon_public_daily_snow_report",
            "source_record_id": "2026-12-13T09:00:00+00:00:anayet",
            "observed_at": "2026-12-13T09:00:00+00:00",
            "depth_min_cm": 20, "depth_max_cm": 40,
        }},
    }
    records = build_normalized_observations("formigal", bundle, snow)
    assert len(records) == 6
    assert {r["source_family"] for r in records} == {"open_meteo", "aramon"}
    assert any(r["variable"] == "snow_depth" and r["value"]["kind"] == "observed" for r in records)
    assert all(r["quality_flag"] == "unchecked" for r in records)


def test_normalizer_does_not_persist_synthetic_or_stale_records():
    bundle = {"data": [], "metadata": {
        "source": "synthetic_demo", "fetched_at": "2026-12-13T10:00:00+00:00",
        "synthetic": True,
    }}
    snow = {"freshness": "stale_cache", "stale": True, "observations": {}}
    assert build_normalized_observations("formigal", bundle, snow) == []


def test_aramon_timeout_uses_cached_report_as_stale(monkeypatch):
    snow_observations._cache.update({
        "expires": 0.0,
        "stored_at": 0.0,
        "value": {
            "provider": "aramon", "report_issued_at": datetime.now(timezone.utc).isoformat(),
            "freshness": "fresh", "observations": {"anayet": {"resort": "formigal"}},
        },
    })
    class Client:
        def __init__(self, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def get(self, *args, **kwargs): raise TimeoutError()
    monkeypatch.setattr(snow_observations.httpx, "AsyncClient", Client)
    result = asyncio.run(snow_observations.fetch_aramon_report(force_refresh=True))
    assert result["stale"] is True
    assert result["is_live"] is False
    assert result["status"] == "stale_cache_source_unavailable"



def test_normalized_observations_are_buffered_when_database_is_disabled(monkeypatch):
    from app import db

    monkeypatch.setattr(db, "_DATABASE_URL", None)
    db._MEMORY_OBSERVATIONS.clear()
    item = {
        "source_family": "aramon",
        "source_id": "aramon_public_daily_snow_report",
        "source_record_id": "2026-12-13T09:00:00+00:00:anayet",
    }
    result = asyncio.run(db.persist_predictions([], "demo", [item]))
    assert result is False
    assert len(db._MEMORY_OBSERVATIONS) == 1
    assert db.persistence_status()["memory_observation_count"] == 1


@pytest.mark.parametrize("mutation", ["duplicate", "out_of_order", "off_hour"])
def test_open_meteo_rejects_non_contiguous_hourly_timeline(mutation):
    hourly = _open_meteo_payload()["hourly"]
    if mutation == "duplicate":
        hourly["time"][10] = hourly["time"][9]
    elif mutation == "out_of_order":
        hourly["time"][10], hourly["time"][11] = hourly["time"][11], hourly["time"][10]
    else:
        hourly["time"][10] = "2026-12-13T10:30"
    with pytest.raises(ValueError, match="timestamps|hourly boundary"):
        weather._validate_open_meteo(hourly)


@pytest.mark.parametrize(
    "field,value",
    [
        ("temperature_2m", float("nan")),
        ("temperature_2m", True),
        ("precipitation", -1.0),
        ("rain", 2.0),
        ("wind_speed_10m", 251.0),
    ],
)
def test_open_meteo_rejects_invalid_physical_values(field, value):
    hourly = _open_meteo_payload()["hourly"]
    hourly[field][5] = value
    with pytest.raises(ValueError):
        weather._validate_open_meteo(hourly)


@pytest.mark.parametrize("invalid_payload", [None, [], "not-an-object"])
def test_open_meteo_rejects_non_object_hourly_payload(invalid_payload):
    with pytest.raises(ValueError, match="payload must be an object"):
        weather._validate_open_meteo(invalid_payload)
