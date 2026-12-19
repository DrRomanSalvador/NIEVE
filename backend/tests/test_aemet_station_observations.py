import asyncio
from datetime import datetime, timezone

import pytest

import app.aemet_open_data as aemet_open_data
import app.aemet_station_observations as aemet_station_observations
from app.aemet_station_observations import parse_aemet_station_observations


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


def test_fetch_aemet_station_observations_uses_official_open_data_for_verified_ids(monkeypatch):
    calls = []

    async def hourly(station_id):
        calls.append(station_id)
        return {
            "status": "AVAILABLE",
            "station_id": station_id,
            "observations": [{"observed_at": "2026-12-19T10:00:00", "temperature_c": 1.0}],
            "observations_returned": 1,
        }

    monkeypatch.setattr(aemet_open_data, "fetch_aemet_hourly_observations", hourly)
    result = asyncio.run(aemet_station_observations.fetch_aemet_station_observations())

    assert calls == ["9445L", "9451F"]
    assert result["status"] == "ONLINE"
    assert result["coverage"] == "AEMET_ROLLING_LAST_12_HOURS"
    assert result["stations"]["formigal"]["status"] == "AVAILABLE"
    assert result["stations"]["panticosa"]["status"] == "AVAILABLE"
    assert result["stations"]["formigal"]["station_name"] == "Formigal, Sarrios"
    assert result["stations"]["panticosa"]["station_name"] == "Panticosa, Petrosos"


def test_fetch_aemet_station_observations_keeps_no_values_as_partial_not_zero(monkeypatch):
    async def hourly(station_id):
        return {
            "status": "AVAILABLE" if station_id == "9445L" else "NO_VALUES_REPORTED",
            "station_id": station_id,
            "observations": [{"observed_at": "2026-12-19T10:00:00"}] if station_id == "9445L" else [],
        }

    monkeypatch.setattr(aemet_open_data, "fetch_aemet_hourly_observations", hourly)
    result = asyncio.run(aemet_station_observations.fetch_aemet_station_observations())

    assert result["status"] == "DEGRADED"
    assert result["stations"]["panticosa"]["status"] == "NO_VALUES_REPORTED"
    assert result["stations"]["panticosa"]["observations"] == []
