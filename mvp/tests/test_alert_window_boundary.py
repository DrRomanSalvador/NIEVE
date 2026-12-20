from datetime import datetime, timedelta, timezone

import server


def test_alert_precipitation_window_excludes_the_24h_endpoint():
    start = datetime(2026, 12, 20, tzinfo=timezone.utc)
    rows = [
        {
            "valid_at": (start + timedelta(hours=offset)).isoformat().replace("+00:00", "Z"),
            "precipitation_mm": 1.0,
            "precipitation_period_hours": 1,
            "wind_gust_kmh": None,
        }
        for offset in range(26)
    ]

    result = server.make_alerts(
        {"Formigal": {"rows": rows, "source": "MET Norway"}},
        "2026-12-20T00:00:00Z",
    )

    precipitation = next(alert for alert in result["alerts"] if alert["type"] == "PRECIPITATION")
    assert precipitation["window_hours"] == 24
    assert precipitation["value_mm"] == 24.0
