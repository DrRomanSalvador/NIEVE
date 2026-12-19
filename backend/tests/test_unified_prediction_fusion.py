import asyncio

from fastapi import HTTPException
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

    async def persisted_evidence(resort):
        return {"resort": resort, "sources": [
            {"id": "ECMWF_OPEN_DATA", "status": "AVAILABLE", "numeric_model_input": False}
        ], "pending_layers": []}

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
    monkeypatch.setattr(main, "load_source_evidence", persisted_evidence)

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
    assert layers["PERSISTED_INDEPENDENT_SOURCE_EVIDENCE"]["payload"]["sources"][0]["id"] == "ECMWF_OPEN_DATA"
    assert layers["PERSISTED_INDEPENDENT_SOURCE_EVIDENCE"]["payload"]["sources"][0]["numeric_model_input"] is False
    assert "CNIG/IGN MDT05 terrain raster" in payload["not_yet_used_as_numerical_prediction_inputs"]


def test_unified_prediction_fusion_fails_closed_for_panticosa_without_commercial_hourly_provider(monkeypatch):
    """Panticosa coordinates do not authorize a synthetic or unapproved commercial forecast."""
    async def osm(resort):
        return {"source_status": "available", "features": []}

    async def sentinel(resort):
        return {"processing_status": "CATALOGUE_METADATA_ONLY_NO_PIXELS_PROCESSED"}

    async def area(resort):
        return {"status": "EMPTY", "feature_count": 0, "features": []}

    async def aemet():
        return {"status": "LISTA_SIN_CLAVE", "stations": []}

    async def persisted_evidence(resort):
        return {"resort": resort, "sources": [
            {"id": "ECMWF_OPEN_DATA", "status": "AVAILABLE", "numeric_model_input": False}
        ], "pending_layers": []}

    async def weather_unavailable(*args):
        raise HTTPException(
            status_code=503,
            detail="Live weather source unavailable or invalid; synthetic fallback is disabled.",
        )

    async def snow_unavailable():
        return {"source": "aramon_public_daily_snow_report", "status": "UNAVAILABLE",
                "freshness": "unavailable", "observations": {}, "is_live": False}

    monkeypatch.setenv("ENABLE_GEOPROCESSING_API", "true")
    monkeypatch.setenv("PILOT_COMMERCIAL_MODE", "true")
    monkeypatch.setattr(main, "_weather_for_request", weather_unavailable)
    monkeypatch.setattr(main, "_snow_report_safe", snow_unavailable)
    monkeypatch.setattr(geospatial_pipeline, "fetch_osm_pistes", osm)
    monkeypatch.setattr(geospatial_pipeline, "fetch_sentinel_catalogue", sentinel)
    monkeypatch.setattr(openskidata, "openskidata_resort_area", area)
    monkeypatch.setattr(aemet_open_data, "fetch_aemet_station_inventory", aemet)
    monkeypatch.setattr(main, "load_source_evidence", persisted_evidence)

    client = TestClient(main.app)
    response = client.get("/api/prediction/fusion?resort=panticosa")

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["status"] == "PARTIAL"
    assert payload["prediction_status"] == "UNAVAILABLE"
    assert payload["prediction"] is None
    assert "synthetic fallback is disabled" in payload["prediction_reason"]
    layers = {item["source_id"]: item for item in payload["evidence_layers"]}
    assert layers["PERSISTED_INDEPENDENT_SOURCE_EVIDENCE"]["payload"]["sources"][0]["id"] == "ECMWF_OPEN_DATA"
    assert {item["source_id"] for item in payload["evidence_layers"]} == {
        "OPENSTREETMAP_PISTES", "COPERNICUS_STAC", "OPENSKIDATA_AREAS",
        "AEMET_OPEN_DATA_STATION_INVENTORY", "PERSISTED_INDEPENDENT_SOURCE_EVIDENCE",
    }



def test_fusion_context_source_timeout_is_reported_without_blocking(monkeypatch):
    async def slow_source():
        await asyncio.sleep(0.1)
        return {"status": "AVAILABLE"}

    monkeypatch.setattr(main, "FUSION_CONTEXT_SOURCE_TIMEOUT_SECONDS", 0.01)
    result = asyncio.run(main._fusion_source("SLOW_OPTIONAL_SOURCE", slow_source()))

    assert result == {
        "source_id": "SLOW_OPTIONAL_SOURCE",
        "status": "TIMEOUT",
        "error_type": "TimeoutError",
        "timeout_seconds": 0.01,
    }
