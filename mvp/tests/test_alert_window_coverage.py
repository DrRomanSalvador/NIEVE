from datetime import datetime, timedelta, timezone

import server


def make_rows(start, offsets, *, period_hours):
    return [
        {
            "valid_at": (start + timedelta(hours=offset)).isoformat().replace("+00:00", "Z"),
            "precipitation_mm": 5.0,
            "precipitation_period_hours": period_hours,
            "wind_gust_kmh": 20.0,
        }
        for offset in offsets
    ]


def test_alerts_require_contiguous_complete_24h_coverage():
    start = datetime(2026, 12, 20, tzinfo=timezone.utc)
    rows = make_rows(start, [hour for hour in range(24) if hour != 12], period_hours=1)

    result = server.make_alerts(
        {"Formigal": {"rows": rows, "source": "MET Norway"}},
        "2026-12-20T00:00:00Z",
    )

    assert result["status"] == "PARTIAL"
    assert "24h_precipitation_window_incomplete" in result["reason"]
    assert "24h_wind_window_incomplete" in result["reason"]
    assert result["alerts"] == []


def test_six_hour_forecast_intervals_cover_a_full_24h_alert_window():
    start = datetime(2026, 12, 20, tzinfo=timezone.utc)
    rows = make_rows(start, (0, 6, 12, 18), period_hours=6)

    result = server.make_alerts(
        {"Formigal": {"rows": rows, "source": "MET Norway"}},
        "2026-12-20T00:00:00Z",
    )

    precipitation = next(alert for alert in result["alerts"] if alert["type"] == "PRECIPITATION")
    assert result["status"] == "PARTIAL"
    assert precipitation["value_mm"] == 20.0
    assert precipitation["window_hours"] == 24
    assert "24h_wind_window_incomplete" in result["reason"]


def test_wind_alert_is_evaluated_when_precipitation_intervals_are_incomplete():
    start = datetime(2026, 12, 20, tzinfo=timezone.utc)
    rows = make_rows(start, range(24), period_hours=1)
    for row in rows:
        row["wind_gust_kmh"] = 75.0
    rows[8]["precipitation_period_hours"] = None

    result = server.make_alerts(
        {"Formigal": {"rows": rows, "source": "MET Norway"}},
        "2026-12-20T00:00:00Z",
    )

    assert result["status"] == "PARTIAL"
    assert any(item["type"] == "WIND_GUST" for item in result["alerts"])
    assert not any(item["type"] == "PRECIPITATION" for item in result["alerts"])


def test_wind_alert_abstains_when_one_hourly_gust_is_missing():
    start = datetime(2026, 12, 20, tzinfo=timezone.utc)
    rows = make_rows(start, range(24), period_hours=1)
    for row in rows:
        row["wind_gust_kmh"] = 75.0
    rows[8]["wind_gust_kmh"] = None

    result = server.make_alerts(
        {"Formigal": {"rows": rows, "source": "MET Norway"}},
        "2026-12-20T00:00:00Z",
    )

    assert result["status"] == "PARTIAL"
    assert not any(item["type"] == "WIND_GUST" for item in result["alerts"])
    assert "24h_wind_window_incomplete" in result["reason"]
