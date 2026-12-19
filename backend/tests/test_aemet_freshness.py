from datetime import datetime, timezone, timedelta
from app.aemet_live import observation_freshness

def test_aemet_observation_is_stale_after_two_hours():
    now = datetime(2026, 12, 19, 14, 0, tzinfo=timezone.utc)
    result = observation_freshness("2026-12-19T11:59:59+00:00", now=now)
    assert result["quality"] == "STALE"
    assert result["valid_time_utc"] == "2026-12-19T11:59:59+00:00"

def test_aemet_observation_within_two_hours_is_fresh():
    now = datetime(2026, 12, 19, 14, 0, tzinfo=timezone.utc)
    assert observation_freshness("2026-12-19T12:00:00Z", now=now)["quality"] == "FRESH"

def test_aemet_naive_timestamp_is_not_assumed_utc():
    result = observation_freshness("2026-12-19T12:00:00")
    assert result["quality"] == "TIMEZONE_OR_TIMESTAMP_UNKNOWN"
    assert result["valid_time_utc"] is None
