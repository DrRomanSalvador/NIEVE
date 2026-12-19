import asyncio

import pytest

import app.aemet_open_data as module


def test_aemet_daily_query_is_bounded_and_requires_an_exact_station_identifier():
    station, start, end = module.validate_daily_query(" 1234A ", "2020-01-01", "2020-12-31")
    assert (station, start, end) == ("1234A", "2020-01-01", "2020-12-31")
    with pytest.raises(ValueError, match="station_id_invalid"):
        module.validate_daily_query("../station", "2020-01-01", "2020-01-02")
    with pytest.raises(ValueError, match="must_not_precede"):
        module.validate_daily_query("1234A", "2021-01-01", "2020-01-01")
    with pytest.raises(ValueError, match="exceeds_366_days"):
        module.validate_daily_query("1234A", "2020-01-01", "2021-01-02")


def test_aemet_metadata_url_is_restricted_to_the_official_host():
    assert module._metadata_url({"estado": 200, "datos": "https://opendata.aemet.es/opendata/sh/abc"}) == \
        "https://opendata.aemet.es/opendata/sh/abc"
    with pytest.raises(ValueError, match="host_rejected"):
        module._metadata_url({"estado": 200, "datos": "https://evil.example/data"})
    with pytest.raises(ValueError, match="not_successful"):
        module._metadata_url({"estado": 401, "datos": "https://opendata.aemet.es/data"})


def test_aemet_inventory_is_explicitly_key_gated(monkeypatch):
    monkeypatch.delenv("AEMET_OPEN_DATA_API_KEY", raising=False)
    result = asyncio.run(module.fetch_aemet_station_inventory(force_refresh=True))
    assert result["status"] == "LISTA_SIN_CLAVE"
    assert result["stations"] == []
    assert result["required_environment_variable"] == "AEMET_OPEN_DATA_API_KEY or AEMET_API_KEY"


def test_aemet_daily_history_preserves_source_fields_and_does_not_claim_snow_depth(monkeypatch):
    monkeypatch.setenv("AEMET_OPEN_DATA_API_KEY", "test-key")

    async def fake_metadata_then_data(path, *, api_key, params=None):
        assert api_key == "test-key"
        assert path.endswith("/estacion/1234A")
        return {"estado": 200}, [{
            "fecha": "2020-01-01",
            "indicativo": "1234A",
            "tmed": "2.3",
            "prec": "4.0",
            "racha": "12.0",
        }]

    monkeypatch.setattr(module, "_metadata_then_data", fake_metadata_then_data)
    result = asyncio.run(module.fetch_aemet_daily_climatology(
        "1234A", "2020-01-01", "2020-01-02", force_refresh=True
    ))
    assert result["status"] == "AVAILABLE"
    assert result["observations_returned"] == 1
    assert result["observations"][0]["variables"] == {
        "tmed": "2.3", "prec": "4.0", "racha": "12.0"
    }
    assert result["measurement_semantics"] == \
        "Daily station climatology. Not snow depth, snow water equivalent or piste condition."
    assert "snow_depth_cm" not in result["observations"][0]


def test_aemet_inventory_endpoint_reports_missing_key_without_fabricating_stations(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main

    monkeypatch.delenv("AEMET_OPEN_DATA_API_KEY", raising=False)
    response = TestClient(main.app).get("/api/v1/observations/aemet/stations")
    assert response.status_code == 200
    assert response.json()["status"] == "LISTA_SIN_CLAVE"
    assert response.json()["stations"] == []


def test_aemet_daily_endpoint_rejects_invalid_date_range():
    from fastapi.testclient import TestClient
    from app import main

    response = TestClient(main.app).get(
        "/api/v1/observations/aemet/climatology/daily",
        params={"station_id": "1234A", "start_date": "2021-01-01", "end_date": "2020-01-01"},
    )
    assert response.status_code == 422


def test_aemet_inventory_exposes_upstream_auth_http_status_without_secret(monkeypatch):
    import httpx

    monkeypatch.setenv("AEMET_OPEN_DATA_API_KEY", "never-print-this-key")
    request = httpx.Request("GET", "https://opendata.aemet.es/opendata/api/test")
    response = httpx.Response(401, request=request)
    error = httpx.HTTPStatusError("upstream rejected request", request=request, response=response)

    async def rejected(*args, **kwargs):
        raise error

    monkeypatch.setattr(module, "_metadata_then_data", rejected)
    result = asyncio.run(module.fetch_aemet_station_inventory(force_refresh=True))
    assert result["status"] == "UNAVAILABLE"
    assert result["upstream_status_code"] == 401
    assert "never-print-this-key" not in str(result)


def test_aemet_inventory_uses_existing_railway_api_key_when_open_data_alias_is_absent(monkeypatch):
    monkeypatch.delenv("AEMET_OPEN_DATA_API_KEY", raising=False)
    monkeypatch.setenv("AEMET_API_KEY", "existing-railway-key")

    async def accepted(path, *, api_key, params=None):
        assert api_key == "existing-railway-key"
        return {"estado": 200}, [{"indicativo": "1234A", "nombre": "Test station"}]

    monkeypatch.setattr(module, "_metadata_then_data", accepted)
    result = asyncio.run(module.fetch_aemet_station_inventory(force_refresh=True))
    assert result["status"] == "AVAILABLE"
    assert result["stations_returned"] == 1


def test_aemet_json_decoder_falls_back_to_legacy_latin1_bytes():
    import httpx

    response = httpx.Response(
        200,
        content=b'[{"indicativo":"1234A","nombre":"Pe\xf1a"}]',
        headers={"content-type": "application/json; charset=utf-8"},
    )
    assert module._decode_json_response(response) == [
        {"indicativo": "1234A", "nombre": "Peña"}
    ]
