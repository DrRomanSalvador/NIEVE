from fastapi.testclient import TestClient

from app import aemet_open_data, geospatial_pipeline, openskidata
from app import main


def test_unified_prediction_fusion_combines_predictions_and_provenance(monkeypatch):
    async def weather(*args):
        return {"data": [{"temperature_c": -2.0}], "metadata": {"source": "fixture_weather", "synthetic": False}}

    async def snow():
        return {"source": "fixture_aramon", "status": "AVAILABLE", "freshness": "fresh",
                "observations": {}, "is_live": True}

    async def result(*args):
        return {"horizons": {"24h": {"snow_continuity_probability": 0.8}}}

    async def persist(*args):
        return None

    async def osm(resort):
        return {"source_status": "available", "features": [{"id": "osm-1"}]}

    async def sentinel(resort):
        return {"processing_status": "CATALOGUE_METADATA_ONLY_NO_PIXELS_PROCESSED",
                "sentinel1_grd": {"count": 1}, "sentinel2_l2a": {"count": 2}}

    async def area(resort):
        return {"status": "SUCCESS", "feature_count": 1, "features": [{"id": "area-1"}]}

    async def aemet():
        return {"status": "LISTA_SIN_CLAVE", "stations": []}

    monkeypatch.setenv("ENABLE_GEOPROCESSING_API", "true")
    monkeypatch.setattr(main, "_weather_for_request", weather)
    monkeypatch.setattr(main, "_snow_report_safe", snow)
    monkeypatch.setattr(main, "_result", result)
    monkeypatch.setattr(main, "persist_predictions", persist)
    monkeypatch.setattr(main, "build_normalized_observations", lambda *args: {})
    monkeypatch.setattr(geospatial_pipeline, "fetch_osm_pistes", osm)
    monkeypatch.setattr(geospatial_pipeline, "fetch_sentinel_catalogue", sentinel)
    monkeypatch.setattr(openskidata, "openskidata_resort_area", area)
    monkeypatch.setattr(aemet_open_data, "fetch_aemet_station_inventory", aemet)

    client = TestClient(main.app)
    response = client.get("/api/prediction/fusion?resort=formigal&mode=open_meteo")

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["prediction_status"] == "AVAILABLE"
    assert payload["prediction"]["piste_count"] > 0
    assert payload["prediction_inputs_current_engine"] == [
        "hourly_weather_forecast", "aramon_sector_snow_depth_observation"
    ]
    layers = {item["source_id"]: item for item in payload["evidence_layers"]}
    assert layers["OPENSTREETMAP_PISTES"]["payload"]["features"]
    assert layers["OPENSKIDATA_AREAS"]["payload"]["feature_count"] == 1
    assert layers["COPERNICUS_STAC"]["payload"]["processing_status"].endswith("NO_PIXELS_PROCESSED")
    assert "CNIG/IGN MDT05 terrain raster and derived terrain features" in payload["not_yet_used_as_numerical_prediction_inputs"]


def test_unified_prediction_fusion_uses_hourly_weather_for_panticosa(monkeypatch):
    async def weather(resort, mode, *args):
        assert resort == "panticosa"
        return {"data": [{"temperature_c": -2.0}], "metadata": {
            "source": "fixture_weather", "synthetic": False,
            "coordinates": {"latitude": 42.70, "longitude": -0.28},
        }}

    async def snow():
        return {"source": "fixture_aramon", "status": "AVAILABLE", "freshness": "fresh",
                "observations": {}, "is_live": True}

    async def result(*args):
        return {"horizons": {"24h": {"snow_continuity_probability": 0.8}}}

    async def persist(*args):
        return None

    async def aemet():
        return {"status": "LISTA_SIN_CLAVE", "stations": []}

    monkeypatch.setenv("ENABLE_GEOPROCESSING_API", "false")
    monkeypatch.setattr(main, "_weather_for_request", weather)
    monkeypatch.setattr(main, "_snow_report_safe", snow)
    monkeypatch.setattr(main, "_result", result)
    monkeypatch.setattr(main, "persist_predictions", persist)
    monkeypatch.setattr(main, "build_normalized_observations", lambda *args: {})
    monkeypatch.setattr(aemet_open_data, "fetch_aemet_station_inventory", aemet)

    client = TestClient(main.app)
    response = client.get("/api/prediction/fusion?resort=panticosa&mode=open_meteo")

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["prediction_status"] == "AVAILABLE"
    assert payload["prediction"]["piste_count"] > 0
    assert payload["prediction"]["weather_provenance"]["coordinates"] == {
        "latitude": 42.70, "longitude": -0.28
    }
    assert payload["prediction_inputs_current_engine"] == [
        "hourly_weather_forecast", "aramon_sector_snow_depth_observation"
    ]


def test_unified_prediction_fusion_keeps_response_when_evidence_source_fails(monkeypatch):
    async def weather(*args):
        return {"data": [{"temperature_c": -2.0}], "metadata": {"source": "fixture_weather", "synthetic": False}}

    async def snow():
        return {"source": "fixture_aramon", "status": "AVAILABLE", "freshness": "fresh",
                "observations": {}, "is_live": True}

    async def result(*args):
        return {"horizons": {"24h": {"snow_continuity_probability": 0.8}}}

    async def persist(*args):
        return None

    async def failed_aemet():
        raise RuntimeError("fixture source failure")

    monkeypatch.setenv("ENABLE_GEOPROCESSING_API", "false")
    monkeypatch.setattr(main, "_weather_for_request", weather)
    monkeypatch.setattr(main, "_snow_report_safe", snow)
    monkeypatch.setattr(main, "_result", result)
    monkeypatch.setattr(main, "persist_predictions", persist)
    monkeypatch.setattr(main, "build_normalized_observations", lambda *args: {})
    monkeypatch.setattr(aemet_open_data, "fetch_aemet_station_inventory", failed_aemet)

    client = TestClient(main.app)
    response = client.get("/api/prediction/fusion?resort=formigal&mode=open_meteo")

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["prediction_status"] == "AVAILABLE"
    assert payload["status"] == "PARTIAL"
    layers = {item["source_id"]: item for item in payload["evidence_layers"]}
    assert layers["AEMET_OPEN_DATA_STATION_INVENTORY"]["status"] == "UNAVAILABLE"
    assert layers["AEMET_OPEN_DATA_STATION_INVENTORY"]["error_type"] == "RuntimeError"
