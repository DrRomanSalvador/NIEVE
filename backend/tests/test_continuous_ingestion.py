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

    assert result == {"status": "DISABLED", "reason": "OPEN_METEO_EXCLUDED_FROM_COMMERCIAL_BUILD"}
    assert captured[0][0] == "weather_formigal"
    assert captured[0][1] is None
    assert captured[0][2]["status"] == "DISABLED"
    assert captured[0][2]["extra"]["free_api_disabled"] is True
    assert captured[0][2]["extra"]["paid_api_disabled"] is True
    assert captured[0][2]["extra"]["reason"] == "OPEN_METEO_EXCLUDED_FROM_COMMERCIAL_BUILD"
