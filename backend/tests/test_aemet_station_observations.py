from datetime import datetime, timezone

import pytest

from app.aemet_station_observations import parse_aemet_daily_summaries, parse_aemet_station_observations


def test_parse_aemet_hourly_observations_with_raw_and_normalized_values():
    html = """
    <html><body><table>
      <tr><th>Hora</th><th>Temp. (°C)</th><th>Viento (km/h)</th><th>Racha (km/h)</th>
          <th>Precp. (mm)</th><th>Pres. (hPa)</th><th>Tend. (hPa)</th><th>Hum. (%)</th></tr>
      <tr><td>Dec 19 09:00</td><td>0.9</td><td>E 6</td><td>SE 17</td>
          <td>2.0</td><td>806.4</td><td>-0.6</td><td>100.0</td></tr>
      <tr><td>Dec 19 08:00</td><td>0.7</td><td>NW 4</td><td>NW 17</td>
          <td>0.9</td><td>806.8</td><td>-0.8</td><td>100.0</td></tr>
    </table></body></html>
    """
    fetched_at = datetime(2026, 12, 19, 10, 0, tzinfo=timezone.utc)
    result = parse_aemet_station_observations(html, resort="formigal", fetched_at=fetched_at)

    assert result["status"] == "AVAILABLE"
    assert result["station_id"] == "9445L"
    assert result["elevation_m"] == 1800
    assert len(result["observations"]) == 2
    latest = result["latest_observation"]
    assert latest["temperature_c"] == 0.9
    assert latest["wind"] == {"direction": "E", "speed_kmh": 6.0, "raw": "E 6"}
    assert latest["gust"]["speed_kmh"] == 17.0
    assert latest["precipitation_mm"] == 2.0
    assert latest["pressure_hpa"] == 806.4
    assert latest["relative_humidity_pct"] == 100.0
    assert latest["observed_at"] == "2026-12-19T08:00:00+00:00"
    assert latest["raw_row"][0] == "Dec 19 09:00"


def test_parse_panticosa_station_uses_its_own_station_identity():
    html = """
    <table><tr><th>Hora</th></tr>
      <tr><td>19 dic 05:00</td><td>1.5</td><td>S 22</td><td>S 33</td>
      <td>0.1</td><td>803.2</td><td>-1.0</td><td>100.0</td></tr>
    </table>
    """
    result = parse_aemet_station_observations(
        html, resort="panticosa",
        fetched_at=datetime(2026, 12, 19, 10, tzinfo=timezone.utc),
    )
    assert result["status"] == "AVAILABLE"
    assert result["station_id"] == "9451F"
    assert result["latest_observation"]["wind"]["speed_kmh"] == 22.0


def test_missing_observations_remain_unavailable_not_zero():
    result = parse_aemet_station_observations("<html><body>Sin datos</body></html>", resort="formigal")
    assert result["status"] == "NO_VALUES_REPORTED"
    assert result["observations"] == []
    assert result["latest_observation"] is None


def test_unknown_station_is_rejected():
    with pytest.raises(ValueError, match="unknown_aemet_station"):
        parse_aemet_station_observations("", resort="panticosa-centro")


def test_parse_aemet_last_seven_daily_summaries():
    html = """
    <html><body><table>
      <tr><th>Día</th><th>Tmax (°C) (Hora)</th><th>Tmin (°C) (Hora)</th>
          <th>Tmed (°C)</th><th>Racha (km/h) (Hora)</th>
          <th>V. máx. (km/h)</th><th>Pr. 00-24 (mm)</th></tr>
      <tr><td>18 dic</td><td>-1.3 03:10</td><td>-3.3 01:30</td><td>-2.0</td>
          <td>36 03:00</td><td>16 03:10</td><td>1.1</td></tr>
      <tr><td>17 dic</td><td>3.9 02:30</td><td>-1.7 22:40</td><td>0.9</td>
          <td>27 15:20</td><td>10 04:40</td><td>8.2</td></tr>
      <tr><td>mar 16</td><td>2.0</td><td>-1.0</td><td>0.5</td>
          <td>20</td><td>10</td><td>0.0</td></tr>
    </table></body></html>
    """
    result = parse_aemet_daily_summaries(
        html, resort="formigal",
        fetched_at=datetime(2026, 12, 19, 10, tzinfo=timezone.utc),
    )
    assert result["status"] == "AVAILABLE"
    assert result["station_id"] == "9445L"
    assert len(result["summaries"]) == 3
    assert result["summaries"][0]["date"] == "2026-12-16"
    latest = result["summaries"][-1]
    assert latest["date"] == "2026-12-18"
    assert latest["tmax_c"] == -1.3
    assert latest["tmin_c"] == -3.3
    assert latest["gust_kmh"] == 36.0
    assert latest["precipitation_00_24_mm"] == 1.1


def test_daily_history_without_rows_is_unavailable_not_zero():
    result = parse_aemet_daily_summaries("<html><body>No data</body></html>", resort="panticosa")
    assert result["status"] == "NO_VALUES_REPORTED"
    assert result["summaries"] == []
