import asyncio
import pytest
from app import weather

def test_commercial_build_rejects_open_meteo_free(monkeypatch):
    monkeypatch.setenv("COMMERCIAL_BUILD", "true")
    with pytest.raises(RuntimeError, match="open_meteo_free_forbidden_in_commercial_build"):
        asyncio.run(weather._forecast_bundle_raw(42.77, -0.36, "public"))
