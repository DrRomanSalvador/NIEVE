import asyncio

import pytest

from app.weather import _forecast_bundle_raw


def test_open_meteo_free_fails_closed_in_commercial_mode(monkeypatch):
    monkeypatch.setenv("PILOT_COMMERCIAL_MODE", "true")
    with pytest.raises(RuntimeError, match="open_meteo_free_disabled_in_commercial_mode"):
        asyncio.run(_forecast_bundle_raw(42.77, -0.36, "public"))
