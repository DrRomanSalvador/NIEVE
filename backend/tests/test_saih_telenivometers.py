from datetime import datetime, timezone

from app.saih_telenivometers import parse_saih_telenivometer_page


def test_saih_parser_extracts_station_snow_depth_and_swe_without_interpolation():
    html = """
    <table>
      <tr><th>Señal</th><th>Valor</th><th>Fecha</th><th>Gráfica</th></tr>
      <tr><td>Altura de Nieve en Bachimaña (cm)</td><td>54 cm</td><td>06/05/2026 05:00</td><td>-</td></tr>
      <tr><td>Equivalente en Agua en Bachimaña (mm)</td><td>212,34 mm</td><td>31/05/2026 23:45</td><td>-</td></tr>
      <tr><td>Temperatura Ambiente Bachimaña (º C)</td><td>6,7º C</td><td>15/05/2026 23:00</td><td>-</td></tr>
    </table>
    """
    station = {"station_id": "N004", "name": "Bachimaña", "url": "https://www.saihebro.com/example"}
    result = parse_saih_telenivometer_page(html, station, fetched_at=datetime(2026, 12, 15, tzinfo=timezone.utc))
    assert result["status"] == "AVAILABLE"
    values = {row["variable"]: row for row in result["observations"]}
    assert values["snow_depth"]["value"] == 54.0
    assert values["snow_depth"]["unit"] == "cm"
    assert values["snow_water_equivalent"]["value"] == 212.34
    assert values["snow_water_equivalent"]["unit"] == "mm"
    assert values["air_temperature"]["value"] == 6.7
    assert all(row["measurement_support"] == "SAIH_TELENIVOMETER_STATION" for row in values.values())


def test_saih_parser_keeps_empty_snow_cell_unavailable_not_zero():
    html = """
    <table>
      <tr><th>Señal</th><th>Valor</th><th>Fecha</th><th>Gráfica</th></tr>
      <tr><td>Altura de Nieve en Canal Roya (cm)</td><td></td><td>25/06/2026 10:45</td><td>-</td></tr>
      <tr><td>Equivalente en Agua Canal Roya (mm)</td><td>-</td><td>23/06/2026 20:00</td><td>-</td></tr>
    </table>
    """
    station = {"station_id": "N003", "name": "Canal Roya", "url": "https://www.saihebro.com/example"}
    result = parse_saih_telenivometer_page(html, station)
    assert result["status"] == "NO_VALUES_REPORTED"
    assert all(row["value"] is None for row in result["observations"])
    assert all(row["status"] == "UNAVAILABLE" for row in result["observations"])


def test_saih_parser_does_not_mix_monthly_or_annual_statistics_with_current_values():
    html = """
    <table>
      <tr><th>Señal</th><th>Valor</th><th>Fecha</th><th>Gráfica</th></tr>
      <tr><td>Altura de Nieve en Bachimaña (cm)</td><td>54 cm</td><td>06/05/2026 05:00</td><td>-</td></tr>
      <tr><td>Equivalente en Agua en Bachimaña (mm)</td><td>212,34 mm</td><td>31/05/2026 23:45</td><td>-</td></tr>
      <tr><td>Temperatura Ambiente Bachimaña (º C)</td><td>6,7º C</td><td>15/05/2026 23:00</td><td>-</td></tr>
      <tr><td>Presión Atmosférica Bachimaña (mbar)</td><td>780,3 mbar</td><td>25/05/2026 21:00</td><td>-</td></tr>
    </table>
    <table>
      <tr><th>Señal</th><th>Día 1</th><th>Mín.</th><th>Med.</th><th>Máx.</th><th>Acum.</th></tr>
      <tr><td>Altura de Nieve en Bachimaña (cm)</td><td>-</td><td>-</td><td>54</td><td>79</td><td>-</td></tr>
    </table>
    """
    station = {"station_id": "N004", "name": "Bachimaña", "url": "https://www.saihebro.com/example"}
    result = parse_saih_telenivometer_page(html, station)
    assert len(result["observations"]) == 4
    assert all(row["status"] == "SOURCE_REPORTED" for row in result["observations"])


def test_saih_telenivometer_api_exposes_live_station_measurements(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main

    async def fake_observations():
        return {
            "source": "SAIH_EBRO_TELENIVOMETER_NETWORK",
            "station_count": 1,
            "stations": [{"station_id": "N004", "status": "AVAILABLE",
                          "observations": [{"variable": "snow_depth", "value": 54.0, "unit": "cm"}]}],
        }

    monkeypatch.setattr(main, "fetch_saih_telenivometers", fake_observations)
    response = TestClient(main.app).get("/api/v1/observations/saih/telenivometers")
    assert response.status_code == 200
    assert response.json()["stations"][0]["observations"][0]["value"] == 54.0


def test_saih_history_is_available_when_current_values_are_missing():
    html = """
    <table>
      <tr><th>Señal</th><th>Valor</th><th>Fecha</th><th>Gráfica</th></tr>
      <tr><td>Altura de Nieve en Canal Roya (cm)</td><td></td><td>25/06/2026 10:45</td><td>-</td></tr>
    </table>
    <h3>Mes anterior (Mayo 2026)</h3>
    <table>
      <tr><th>Señal</th><th>Día 1</th><th>Mínimo</th><th>Media</th><th>Máximo</th><th>Acum.</th></tr>
      <tr><td>Altura de Nieve en Canal Roya (cm)</td><td>-</td><td>-</td><td>54</td><td>79</td><td>-</td></tr>
    </table>
    """
    station = {"station_id":"N003","name":"Canal Roya","url":"https://www.saihebro.com/example"}
    result = parse_saih_telenivometer_page(html,station)
    assert result["status"] == "HISTORICAL_ONLY"
    assert result["observations"][0]["value"] is None
    assert result["historical_statistics"][0]["period"] == "CURRENT_MONTH"
    assert result["historical_statistics"][0]["mean"] == 54.0
