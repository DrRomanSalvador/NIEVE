import asyncio
import json
import time
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime

import httpx
import pytest

import app.met_norway_weather as provider


def _entry(timestamp, *, step=1, precipitation=1.5, wind=10.0):
    period_key = "next_1_hours" if step == 1 else "next_6_hours"
    return {
        "time": timestamp.isoformat().replace("+00:00", "Z"),
        "data": {
            "instant": {
                "details": {
                    "air_temperature": -4.5,
                    "wind_speed": wind,
                    "wind_speed_of_gust": 15.0,
                    "wind_from_direction": 270.0,
                    "relative_humidity": 85.0,
                    "cloud_area_fraction": 70.0,
                    "air_pressure_at_sea_level": 850.0,
                    "dew_point_temperature": -6.0,
                }
            },
            period_key: {
                "summary": {"symbol_code": "snow"},
                "details": {
                    "precipitation_amount": precipitation,
                    "probability_of_precipitation": 80.0,
                },
            },
        },
    }


def _payload(times=None):
    start = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    default_hourly = times is None
    if times is None:
        times = list(range(49))
    rows = []
    for offset in times:
        step = 1 if default_hourly or offset <= 1 else 6
        rows.append(_entry(start + timedelta(hours=offset), step=step))
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": [-0.3928, 42.7625, 1800.0]}, "properties": {"timeseries": rows}}


@pytest.fixture(autouse=True)
def clear_provider_cache(monkeypatch):
    provider._cache.clear()
    provider._locks.clear()
    monkeypatch.delenv("MET_NORWAY_USER_AGENT", raising=False)


def test_parser_preserves_irregular_intervals_and_interval_precipitation():
    parsed = provider.parse_locationforecast(
        _payload([0, 1, 7]),
        retrieved_at=datetime(2026, 12, 22, 0, tzinfo=timezone.utc),
    )
    rows = parsed["rows"]
    assert len(rows) == 3
    assert parsed["metadata"]["time_step_hours_observed"] == [1, 6]
    assert parsed["metadata"]["irregular_intervals_preserved"] is True
    assert rows[0]["precipitation_mm"] == 1.5
    assert rows[0]["precipitation_period_hours"] == 1
    assert rows[2]["precipitation_period_hours"] == 6
    assert rows[0]["wind_kmh"] == 36.0
    assert rows[0]["wind_gust_kmh"] == 54.0
    assert "snowfall_cm" not in rows[0]
    assert parsed["metadata"]["model_engine_input"] is False
    assert parsed["metadata"]["grid_point_status"] == "available"
    assert parsed["metadata"]["provider_grid_point"]["altitude_m"] == 1800.0


def test_parser_does_not_interpolate_or_fill_missing_forecast_values():
    payload = _payload([0, 6, 12])
    payload["properties"]["timeseries"][1]["data"]["instant"]["details"]["air_temperature"] = None
    parsed = provider.parse_locationforecast(payload)
    assert len(parsed["rows"]) == 3
    assert parsed["rows"][1]["temperature_c"] is None
    assert parsed["rows"][1]["time"].endswith("+00:00")


def test_parser_rejects_naive_timestamps():
    payload = _payload([0, 1])
    payload["properties"]["timeseries"][0]["time"] = "2026-12-22T00:00:00"
    with pytest.raises(ValueError, match="timezone_aware"):
        provider.parse_locationforecast(payload)


def test_parser_rejects_duplicate_or_out_of_order_timestamps():
    payload = _payload([0, 1, 1])
    with pytest.raises(ValueError, match="strictly_increasing"):
        provider.parse_locationforecast(payload)


def test_parser_rejects_gaps_larger_than_twelve_hours():
    payload = _payload([0, 13])
    with pytest.raises(ValueError, match="gap_over_12h"):
        provider.parse_locationforecast(payload)


def test_parser_rejects_nonfinite_or_physically_implausible_wind():
    payload = _payload([0, 1])
    payload["properties"]["timeseries"][0]["data"]["instant"]["details"]["wind_speed"] = float("nan")
    with pytest.raises(ValueError, match="wind_speed_ms_outside_supported_range"):
        provider.parse_locationforecast(payload)


def test_parser_rejects_empty_or_incomplete_timeseries():
    with pytest.raises(ValueError, match="timeseries_missing"):
        provider.parse_locationforecast({"properties": {"timeseries": []}})


class _Response:
    def __init__(self, payload, headers=None, status_code=200):
        self.status_code = status_code
        self.headers = headers or {}
        self.content = json.dumps(payload).encode("utf-8")

    def raise_for_status(self):
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("bad status", request=None, response=self)


class _Client:
    calls = 0
    seen_headers = None
    response = None
    error = None

    def __init__(self, *args, **kwargs):
        type(self).seen_headers = kwargs.get("headers", {})

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def get(self, url, *, params=None):
        type(self).calls += 1
        if type(self).error:
            raise type(self).error
        return type(self).response


def test_fetch_identifies_application_and_obeys_three_hour_minimum_cache(monkeypatch):
    now = datetime.now(timezone.utc)
    _Client.calls = 0
    _Client.error = None
    _Client.response = _Response(
        _payload(),
        headers={
            "Last-Modified": format_datetime(now - timedelta(minutes=5), usegmt=True),
            "Expires": format_datetime(now + timedelta(hours=1), usegmt=True),
        },
    )
    monkeypatch.delenv("MET_NORWAY_USER_AGENT", raising=False)
    monkeypatch.setattr(provider.httpx, "AsyncClient", _Client)

    first = asyncio.run(provider.fetch_met_norway_forecast("formigal"))
    second = asyncio.run(provider.fetch_met_norway_forecast("formigal"))

    assert first["status"] == "AVAILABLE"
    assert first["metadata"]["source_id"] == provider.SOURCE_ID
    assert first["metadata"]["commercial_use_permitted"] is True
    assert first["metadata"]["attribution"] == provider.ATTRIBUTION
    assert first["metadata"]["source_age_seconds"] is not None
    assert first["metadata"]["provider_grid_point"]["latitude"] == 42.7625
    assert first["metadata"]["provider_grid_point"]["longitude"] == -0.3928
    assert second["metadata"]["served_from_cache"] is True
    assert _Client.calls == 1
    assert "https://github.com/aramonnieve/NIEVE" in _Client.seen_headers["User-Agent"]
    assert "@" not in _Client.seen_headers["User-Agent"]
    cache = next(iter(provider._cache.values()))
    assert cache["expires_monotonic"] - cache["fetched_monotonic"] >= provider.MIN_CACHE_SECONDS - 2


def test_fetch_fails_closed_without_contact_in_user_agent(monkeypatch):
    _Client.calls = 0
    monkeypatch.setenv("MET_NORWAY_USER_AGENT", "NIEVE/0.1 no-contact")
    monkeypatch.setattr(provider.httpx, "AsyncClient", _Client)
    result = asyncio.run(provider.fetch_met_norway_forecast("formigal"))
    assert result["status"] == "UNAVAILABLE"
    assert result["rows"] == []
    assert result["metadata"]["error_code"] == "MET_NORWAY_USER_AGENT_CONTACT_REQUIRED"
    assert _Client.calls == 0


def test_fetch_retains_stale_cache_as_degraded_not_live(monkeypatch):
    now = datetime.now(timezone.utc)
    parsed = provider.parse_locationforecast(_payload())
    old = now - timedelta(hours=13)
    provider._cache[(42.7625, -0.3928)] = {
        "payload": {"status": "AVAILABLE", "resort": "formigal", **parsed},
        "status": "AVAILABLE",
        "source_updated_at": old.isoformat(),
        "source_age_seconds": 13 * 3600,
        "last_modified": format_datetime(old, usegmt=True),
        "cache_expires_at": old.isoformat(),
        "retrieved_at": old.isoformat(),
        "fetched_monotonic": time.monotonic() - 13 * 3600,
        "expires_monotonic": 0,
    }
    _Client.calls = 0
    _Client.error = httpx.ConnectError("offline")
    monkeypatch.setenv("MET_NORWAY_USER_AGENT", "NIEVE/0.1 https://github.com/aramonnieve/NIEVE")
    monkeypatch.setattr(provider.httpx, "AsyncClient", _Client)

    result = asyncio.run(provider.fetch_met_norway_forecast("formigal"))

    assert result["status"] == "DEGRADED"
    assert result["metadata"]["stale"] is True
    assert result["metadata"]["fallback_reason"] == "ConnectError"
    assert len(result["rows"]) == 49


def test_fetch_does_not_reuse_cache_older_than_stale_limit(monkeypatch):
    now = datetime.now(timezone.utc)
    parsed = provider.parse_locationforecast(_payload())
    old = now - timedelta(hours=20)
    provider._cache[(42.7625, -0.3928)] = {
        "payload": {"status": "AVAILABLE", "resort": "formigal", **parsed},
        "status": "AVAILABLE",
        "source_updated_at": old.isoformat(),
        "source_age_seconds": 20 * 3600,
        "last_modified": format_datetime(old, usegmt=True),
        "cache_expires_at": old.isoformat(),
        "retrieved_at": old.isoformat(),
        "fetched_monotonic": time.monotonic() - 20 * 3600,
        "expires_monotonic": 0,
    }
    _Client.calls = 0
    _Client.error = httpx.ConnectError("offline")
    monkeypatch.setenv("MET_NORWAY_USER_AGENT", "NIEVE/0.1 test@example.org")
    monkeypatch.setattr(provider.httpx, "AsyncClient", _Client)

    result = asyncio.run(provider.fetch_met_norway_forecast("formigal"))

    assert result["status"] == "UNAVAILABLE"
    assert result["rows"] == []



def test_cache_hit_recomputes_age_and_degrades_when_provider_timestamp_is_old():
    now = datetime.now(timezone.utc)
    parsed = provider.parse_locationforecast(_payload())
    old = now - timedelta(hours=13)
    provider._cache[(42.7625, -0.3928)] = {
        "payload": {"status": "AVAILABLE", "resort": "formigal", **parsed},
        "status": "AVAILABLE",
        "source_updated_at": old.isoformat(),
        "source_age_seconds": 0,
        "last_modified": format_datetime(old, usegmt=True),
        "cache_expires_at": (now + timedelta(hours=2)).isoformat(),
        "retrieved_at": now.isoformat(),
        "fetched_monotonic": time.monotonic(),
        "expires_monotonic": time.monotonic() + 7200,
    }

    result = asyncio.run(provider.fetch_met_norway_forecast("formigal"))

    assert result["status"] == "DEGRADED"
    assert result["metadata"]["stale"] is True
    assert result["metadata"]["source_age_seconds"] >= 12 * 3600


def test_not_modified_response_uses_conditional_request_and_keeps_source_timestamp(monkeypatch):
    now = datetime.now(timezone.utc)
    parsed = provider.parse_locationforecast(_payload())
    source_updated = now - timedelta(hours=1)
    last_modified = format_datetime(source_updated, usegmt=True)
    provider._cache[(42.7625, -0.3928)] = {
        "payload": {"status": "AVAILABLE", "resort": "formigal", **parsed},
        "status": "AVAILABLE",
        "source_updated_at": source_updated.isoformat(),
        "source_age_seconds": 3600,
        "last_modified": last_modified,
        "cache_expires_at": (now - timedelta(minutes=1)).isoformat(),
        "retrieved_at": (now - timedelta(hours=3)).isoformat(),
        "fetched_monotonic": time.monotonic() - 3 * 3600,
        "expires_monotonic": 0,
    }
    _Client.calls = 0
    _Client.error = None
    _Client.response = _Response(
        _payload(), headers={"Expires": format_datetime(now + timedelta(hours=1), usegmt=True)},
        status_code=304,
    )
    monkeypatch.setenv("MET_NORWAY_USER_AGENT", "NIEVE/0.1 https://github.com/aramonnieve/NIEVE")
    monkeypatch.setattr(provider.httpx, "AsyncClient", _Client)

    result = asyncio.run(provider.fetch_met_norway_forecast("formigal"))

    assert result["status"] == "AVAILABLE"
    assert result["metadata"]["served_from_cache"] is True
    assert result["metadata"]["source_updated_at"] == source_updated.isoformat()
    assert result["metadata"]["last_checked_at"] >= now.isoformat()
    assert len(result["rows"]) == 49
    assert _Client.seen_headers["If-Modified-Since"] == last_modified



def test_fetch_degrades_sparse_payload_even_when_time_horizon_is_24_hours(monkeypatch):
    now = datetime.now(timezone.utc)
    _Client.calls = 0
    _Client.error = None
    _Client.response = _Response(
        _payload([0, 12, 24]),
        headers={"Last-Modified": format_datetime(now - timedelta(minutes=5), usegmt=True)},
    )
    monkeypatch.setenv("MET_NORWAY_USER_AGENT", "NIEVE/0.1 https://github.com/aramonnieve/NIEVE")
    monkeypatch.setattr(provider.httpx, "AsyncClient", _Client)

    result = asyncio.run(provider.fetch_met_norway_forecast("formigal"))

    assert result["status"] == "DEGRADED"
    assert result["metadata"]["row_count"] == 3
    assert result["metadata"]["horizon_hours"] == 24



def test_fetch_rejects_provider_last_modified_timestamp_far_in_future(monkeypatch):
    now = datetime.now(timezone.utc)
    _Client.calls = 0
    _Client.error = None
    _Client.response = _Response(
        _payload(),
        headers={"Last-Modified": format_datetime(now + timedelta(hours=1), usegmt=True)},
    )
    monkeypatch.setenv("MET_NORWAY_USER_AGENT", "NIEVE/0.1 https://github.com/aramonnieve/NIEVE")
    monkeypatch.setattr(provider.httpx, "AsyncClient", _Client)

    result = asyncio.run(provider.fetch_met_norway_forecast("formigal"))

    assert result["status"] == "UNAVAILABLE"
    assert result["rows"] == []
    assert result["metadata"]["error_code"] == "ValueError"


def test_fetch_without_provider_update_timestamp_is_degraded(monkeypatch):
    now = datetime.now(timezone.utc)
    _Client.calls = 0
    _Client.error = None
    _Client.response = _Response(_payload(), headers={})
    monkeypatch.setenv("MET_NORWAY_USER_AGENT", "NIEVE/0.1 https://github.com/aramonnieve/NIEVE")
    monkeypatch.setattr(provider.httpx, "AsyncClient", _Client)

    result = asyncio.run(provider.fetch_met_norway_forecast("formigal"))

    assert result["status"] == "DEGRADED"
    assert result["metadata"]["source_updated_at"] is None
    assert result["metadata"]["stale"] is True



def test_parser_rejects_grid_point_that_does_not_match_requested_resort():
    payload = _payload([0, 1])
    payload["geometry"]["coordinates"] = [-3.0, 42.7, 1800.0]
    with pytest.raises(ValueError, match="grid_point_mismatch"):
        provider.parse_locationforecast(payload, requested_lat=42.7625, requested_lon=-0.3928)


def test_parser_marks_missing_grid_point_unavailable():
    payload = _payload([0, 1])
    payload.pop("geometry")
    parsed = provider.parse_locationforecast(payload)
    assert parsed["metadata"]["provider_grid_point"] is None
    assert parsed["metadata"]["grid_point_status"] == "unavailable"
