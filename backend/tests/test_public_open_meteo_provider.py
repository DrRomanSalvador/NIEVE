import asyncio
import json
from datetime import datetime, timedelta, timezone

from app import weather


def test_public_open_meteo_response_keeps_public_provider_identity(monkeypatch):
    start = datetime(2026, 12, 17, tzinfo=timezone.utc)
    times = [(start + timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(336)]
    hourly = {
        "time": times,
        "temperature_2m": [-2.0] * 336,
        "precipitation": [0.1] * 336,
        "rain": [0.0] * 336,
        "snowfall": [0.2] * 336,
        "wind_speed_10m": [12.0] * 336,
        "shortwave_radiation": [40.0] * 336,
        "freezing_level_height": [1500.0] * 336,
    }
    raw = json.dumps({"hourly": hourly, "elevation": 1469}).encode()

    class Response:
        content = raw
        def raise_for_status(self):
            return None

    class Client:
        def __init__(self, **kwargs):
            pass
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return None
        async def get(self, *args, **kwargs):
            return Response()

    monkeypatch.setattr(weather.httpx, "AsyncClient", Client)
    weather._cache.clear()
    result = asyncio.run(weather._forecast_bundle_raw(42.77, -0.36, "public"))

    assert result["metadata"]["source"] == "open_meteo_public"
    assert result["metadata"]["synthetic"] is False
    assert len(result["data"]) == 336
