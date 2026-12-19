import asyncio
from types import SimpleNamespace
import pytest

from app import predictor_api

class FakeAifs:
    async def forecast(self, **kwargs):
        assert kwargs["latitude"] == predictor_api.STATIONS["formigal"]["latitude"]
        rows = [{
            "source": "ECMWF_AIFS_SINGLE", "variable": "temperature",
            "value": 0.0, "unit": "degC", "data_type": "FORECAST",
            "valid_time": "2026-12-19T06:00:00+00:00", "lead_time_hours": 6,
            "step": "0-6h", "quality": "NEAREST_GRID_NODE_NO_INTERPOLATION",
        }]
        return SimpleNamespace(data={"rows": rows, "run_issued_at_utc":"2026-12-19T00:00:00+00:00",
                                     "grid_resolution_degrees":0.25,"attribution":"ECMWF CC BY 4.0"})

def test_forecast_contract_returns_separate_sources_for_formigal(monkeypatch):
    async def observations(station_id):
        return {"status":"UNAVAILABLE","error_code":"aemet_open_data_api_key_not_configured"}
    async def municipal(municipality_id, hourly=False):
        assert municipality_id == "22204" and hourly is True
        return {"status":"UNAVAILABLE","error_code":"aemet_open_data_api_key_not_configured"}
    monkeypatch.setattr(predictor_api, "fetch_aemet_live_observations", observations)
    monkeypatch.setattr(predictor_api, "fetch_aemet_municipal_forecast", municipal)
    result = asyncio.run(predictor_api.build_station_forecast("formigal", aifs_adapter=FakeAifs()))
    assert result["station"] == "formigal"
    assert result["generated_at"].endswith("+00:00")
    assert result["forecast"][0]["source"] == "ECMWF_AIFS_SINGLE"
    assert result["forecast"][0]["lead_time_hours"] == 6
    assert result["sources"]["AEMET_OBSERVATION"]["status"] == "NO_DISPONIBLE"
    assert result["sources"]["AEMET_MUNICIPAL_HOURLY"]["status"] == "NO_DISPONIBLE"
    assert result["sources"]["COPERNICUS_CLMS"]["data"] is None
    assert result["interpolation"] == "none"

def test_forecast_contract_accepts_panticosa_and_station_code(monkeypatch):
    class PanticosaAifs:
        async def forecast(self, **kwargs):
            assert kwargs["latitude"] == predictor_api.STATIONS["panticosa"]["latitude"]
            return SimpleNamespace(data={"rows":[],"run_issued_at_utc":None,
                                         "grid_resolution_degrees":0.25,"attribution":"ECMWF"})
    async def observations(station_id):
        assert station_id == "9451F"
        return {"status":"UNAVAILABLE","error_code":"missing_key"}
    async def municipal(municipality_id, hourly=False):
        assert municipality_id == "22170"
        return {"status":"UNAVAILABLE","error_code":"missing_key"}
    monkeypatch.setattr(predictor_api, "fetch_aemet_live_observations", observations)
    monkeypatch.setattr(predictor_api, "fetch_aemet_municipal_forecast", municipal)
    result = asyncio.run(predictor_api.build_station_forecast("panticosa", aifs_adapter=PanticosaAifs()))
    assert result["station"] == "panticosa"
    assert result["station_reference"]["aemet_station_id"] == "9451F"

def test_unknown_station_is_rejected():
    with pytest.raises(Exception):
        asyncio.run(predictor_api.build_station_forecast("unknown", aifs_adapter=FakeAifs()))


def test_aemet_observations_are_separate_unit_labelled_rows():
    rows = predictor_api._aemet_observation_rows([{
        "station_id":"9445L", "observed_at":"2026-12-19T12:00:00",
        "valid_time_utc":None, "quality":"TIMEZONE_OR_TIMESTAMP_UNKNOWN",
        "temperature_c":-2.0, "precipitation_mm":None, "wind_speed_ms":4.0,
    }])
    assert len(rows) == 2
    assert {row["source"] for row in rows} == {"AEMET_OPEN_DATA"}
    assert all(row["data_type"] == "OBSERVATION" for row in rows)
    assert all(row["lead_time_hours"] is None for row in rows)
    assert {row["unit"] for row in rows} == {"degC","m_s-1"}
    assert all(row["quality"] == "TIMEZONE_OR_TIMESTAMP_UNKNOWN" for row in rows)
