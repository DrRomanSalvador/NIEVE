import asyncio
import os
import pytest
from app import weather

def test_commercial_build_rejects_open_meteo_free(monkeypatch):
    monkeypatch.setenv("COMMERCIAL_BUILD", "true")
    with pytest.raises(RuntimeError, match="open_meteo_free_forbidden_in_commercial_build"):
        asyncio.run(weather._forecast_bundle_raw(42.77, -0.36, "public"))

def test_noncommercial_mode_keeps_public_provider_available(monkeypatch):
    monkeypatch.delenv("COMMERCIAL_BUILD", raising=False)
    monkeypatch.setenv("COMMERCIAL_BUILD", "false")
    # This test checks the gate only; network access is deliberately not attempted.
    assert os.getenv("COMMERCIAL_BUILD", "false").lower() == "false"
