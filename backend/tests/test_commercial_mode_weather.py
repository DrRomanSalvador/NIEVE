import asyncio

import pytest
from fastapi import HTTPException

from app import ingestion_scheduler
from app.main import _weather_uncached


def test_commercial_mode_never_calls_open_meteo_ingestion(monkeypatch):
    monkeypatch.setenv("PILOT_COMMERCIAL_MODE", "true")
    monkeypatch.setenv("OPEN_METEO_API_KEY", "test-key")
    monkeypatch.setenv("OPEN_METEO_BASE_URL", "https://customer-api.open-meteo.com/v1/forecast")

    def forbidden(*args, **kwargs):
        raise AssertionError("Open-Meteo adapter must not be called in commercial mode")

    monkeypatch.setattr(ingestion_scheduler, "forecast_bundle", forbidden)
    result = asyncio.run(ingestion_scheduler.ingest_open_meteo("formigal"))
    assert result["status"] == "DISABLED"
    assert result["reason"] == "OPEN_METEO_EXCLUDED_FROM_COMMERCIAL_PILOT"


@pytest.mark.parametrize("mode", ["demo", "public", "open_meteo"])
def test_commercial_mode_unblocks_route_but_fails_closed_without_approved_hourly_provider(monkeypatch, mode):
    monkeypatch.setenv("PILOT_COMMERCIAL_MODE", "true")
    with pytest.raises(HTTPException) as exc:
        asyncio.run(_weather_uncached("formigal", mode))
    assert exc.value.status_code == 503
    assert "synthetic fallback is disabled" in exc.value.detail
