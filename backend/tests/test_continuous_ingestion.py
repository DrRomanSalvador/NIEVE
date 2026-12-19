import asyncio

from app import continuous_ingestion, weather


def test_ingest_weather_removes_binary_payload_before_jsonb_store(monkeypatch):
    captured = []

    async def fake_forecast_bundle(lat, lon, mode):
        return {
            "data": [{"time": "2026-12-17T00:00:00+00:00"}],
            "raw_payload_bytes": b'{"provider":"open_meteo"}',
            "metadata": {
                "source": "open_meteo_public",
                "synthetic": False,
                "snapshot_id": "a" * 24,
            },
        }

    def fake_put(source, payload, **kwargs):
        captured.append((source, payload, kwargs))
        return {"source": source, "backend": "postgresql"}

    monkeypatch.setattr(weather, "forecast_bundle", fake_forecast_bundle)
    monkeypatch.setattr(continuous_ingestion.continuous_store, "put", fake_put)

    result = asyncio.run(continuous_ingestion.ingest_weather("formigal"))

    assert result["status"] == "ONLINE"
    full = next(payload for source, payload, _ in captured if source == "weather_formigal_full")
    assert "raw_payload_bytes" not in full
    assert full["metadata"]["source"] == "open_meteo_public"


def test_ingest_weather_disables_free_api_in_commercial_pilot(monkeypatch):
    captured = []

    def fake_put(source, payload, **kwargs):
        captured.append((source, payload, kwargs))
        return {"source": source, "backend": "postgresql"}

    monkeypatch.setenv("PILOT_COMMERCIAL_MODE", "true")
    monkeypatch.delenv("OPEN_METEO_API_KEY", raising=False)
    monkeypatch.setattr(continuous_ingestion.continuous_store, "put", fake_put)

    result = asyncio.run(continuous_ingestion.ingest_weather("formigal"))

    assert result == {"status": "DISABLED", "reason": "COMMERCIAL_LICENSE_REQUIRED"}
    assert captured[0][0] == "weather_formigal"
    assert captured[0][1] is None
    assert captured[0][2]["status"] == "DISABLED"
    assert captured[0][2]["extra"]["free_api_disabled"] is True


def test_ecmwf_large_download_is_disabled_by_default_in_commercial_pilot(monkeypatch):
    captured = []

    def fake_put(source, payload, **kwargs):
        captured.append((source, payload, kwargs))
        return {"source": source, "backend": "postgresql"}

    async def forbidden_retry(*args, **kwargs):
        raise AssertionError("ECMWF download must not be attempted")

    monkeypatch.setenv("PILOT_COMMERCIAL_MODE", "true")
    monkeypatch.setenv("PILOT_ECMWF_ENABLED", "false")
    monkeypatch.setenv("ECMWF_OPEN_DATA_ENABLED", "true")
    monkeypatch.setattr(continuous_ingestion.continuous_store, "put", fake_put)
    monkeypatch.setattr(continuous_ingestion, "_retry", forbidden_retry)

    result = asyncio.run(continuous_ingestion.ingest_ecmwf())

    assert result == {"status": "DISABLED", "reason": "PILOT_ECMWF_NOT_ENABLED"}
    assert captured[0][0] == "ecmwf_open_data"
    assert captured[0][2]["status"] == "DISABLED"
    assert captured[0][2]["extra"]["reason"] == "PILOT_ECMWF_NOT_ENABLED"
