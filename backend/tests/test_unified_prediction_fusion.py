import asyncio

from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import aemet_open_data, geospatial_pipeline, openskidata
from app import main



def _patch_live_layers(monkeypatch):
    async def aemet_observations():
        return {"status": "ONLINE", "stations": {"formigal": {"status": "AVAILABLE"}}}

    async def saih():
        return {"status": "AVAILABLE", "live_station_pages": {"stations": [{"station_id": "N004"}]},
                "historical_summary_only": {"source_id": "SAIH_EBRO_TELENIVOMETER_HISTORICAL_SUMMARIES"}}

    async def dem(resort):
        return {"status": "AVAILABLE", "source_id": "CNIG_MDT05",
                "terrain_features": {"status": "AVAILABLE"}}

    async def sentinel2(resort):
        return {"status": "AVAILABLE", "source_id": "COPERNICUS_SENTINEL2",
                "snow_cover_fraction": 0.6,
                "measurement": "SNOW_COVER_FRACTION_NOT_SNOW_DEPTH"}

    async def erhin():
        return {"status": "AVAILABLE", "field_campaigns": {"campaigns": []},
                "historical_coverage": {"status": "OK"}}

    monkeypatch.setattr(main, "fetch_aemet_station_observations", aemet_observations)
    monkeypatch.setattr(main, "_fusion_saih_context", saih)
    monkeypatch.setattr(main, "_fusion_dem_for_resort", dem)
    monkeypatch.setattr(main, "_fusion_sentinel2_for_resort", sentinel2)
    monkeypatch.setattr(main, "_fusion_erhin_context", erhin)


def test_unified_prediction_fusion_combines_predictions_and_provenance(monkeypatch):
    _patch_live_layers(monkeypatch)
    async def weather(*args):
        return {"data": [{"temperature_c": -2.0}], "metadata": {"source": "fixture_weather", "synthetic": False}}

    async def snow():
        return {"source": "fixture_aramon", "status": "AVAILABLE", "freshness": "fresh",
                "observations": {}, "is_live": True}

    async def result(*args):
        return {"horizons": {"24h": {"snow_continuity_probability": 0.8}}}

    async def persist(*args, **kwargs):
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
    assert payload["prediction_status"] == "EXPERIMENTAL"
    assert payload["decision_readiness"]["status"] == "NOT_DECISION_READY"
    assert payload["decision_readiness"]["decision_grade"] is False
    assert payload["decision_readiness"]["model_validation_status"] == "NOT_VALIDATED_FOR_OPERATIONAL_DECISIONS"
    assert "synthetic, unobserved prior" in payload["prediction_reason"]
    assert payload["prediction"]["status"] == "EXPERIMENTAL"
    assert payload["prediction"]["initial_state"] == "synthetic_unobserved_prior"
    assert payload["prediction"]["piste_count"] > 0
    assert payload["prediction_inputs_current_engine"] == [
        "hourly_weather_forecast", "synthetic_unobserved_initial_snowpack_prior"
    ]
    layers = {item["source_id"]: item for item in payload["evidence_layers"]}
    assert layers["OPENSTREETMAP_PISTES"]["payload"]["features"]
    assert layers["OPENSKIDATA_AREAS"]["payload"]["feature_count"] == 1
    assert layers["COPERNICUS_STAC_CATALOGUE"]["payload"]["processing_status"].endswith("NO_PIXELS_PROCESSED")
    assert layers["PERSISTED_INDEPENDENT_SOURCE_EVIDENCE"]["payload"]["sources"][0]["id"] == "ECMWF_OPEN_DATA"
    assert layers["PERSISTED_INDEPENDENT_SOURCE_EVIDENCE"]["payload"]["sources"][0]["numeric_model_input"] is False
    assert any(item.startswith("CNIG MDT05:") for item in payload["not_yet_used_as_numerical_prediction_inputs"])


def test_unified_prediction_fusion_fails_closed_for_panticosa_without_commercial_hourly_provider(monkeypatch):
    _patch_live_layers(monkeypatch)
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
    assert {
        "OPENSTREETMAP_PISTES", "COPERNICUS_STAC_CATALOGUE", "OPENSKIDATA_AREAS",
        "AEMET_HOURLY_STATION_OBSERVATIONS", "AEMET_OPEN_DATA_STATION_INVENTORY",
        "SAIH_TELENIVOMETER_LIVE_AND_HISTORICAL", "ERHIN_FIELD_AND_HISTORICAL_CONTEXT",
        "CNIG_MDT05_TERRAIN", "COPERNICUS_SENTINEL2_PROCESSED_SNOW_COVER",
        "PERSISTED_INDEPENDENT_SOURCE_EVIDENCE",
    } <= {item["source_id"] for item in payload["evidence_layers"]}



def test_fusion_context_source_timeout_is_reported_without_blocking(monkeypatch):
    async def slow_source():
        await asyncio.sleep(0.1)
        return {"status": "AVAILABLE"}

    monkeypatch.setattr(main, "FUSION_CONTEXT_SOURCE_TIMEOUT_SECONDS", 0.01)
    result = asyncio.run(main._fusion_source("SLOW_OPTIONAL_SOURCE", slow_source))

    assert result == {
        "source_id": "SLOW_OPTIONAL_SOURCE",
        "status": "TIMEOUT",
        "error_type": "TimeoutError",
        "timeout_seconds": 0.01,
    }



def test_fusion_context_source_captures_synchronous_adapter_failure():
    def broken_source():
        raise RuntimeError("adapter initialization failed")

    result = asyncio.run(main._fusion_source("BROKEN_SYNC_SOURCE", broken_source))

    assert result == {
        "source_id": "BROKEN_SYNC_SOURCE",
        "status": "UNAVAILABLE",
        "error_type": "RuntimeError",
    }

def test_unified_prediction_fusion_abstains_when_weather_adapter_raises_unexpected_error(monkeypatch):
    _patch_live_layers(monkeypatch)

    async def weather(*args):
        raise RuntimeError("fixture provider parser failure")

    async def snow():
        return {"source": "fixture_aramon", "status": "UNAVAILABLE",
                "freshness": "unavailable", "observations": {}, "is_live": False}

    async def aemet():
        return {"status": "LISTA_SIN_CLAVE", "stations": []}

    async def persisted_evidence(resort):
        return {"resort": resort, "sources": [], "pending_layers": []}

    monkeypatch.setenv("ENABLE_GEOPROCESSING_API", "false")
    monkeypatch.setenv("PILOT_COMMERCIAL_MODE", "false")
    monkeypatch.setattr(main, "_weather_for_request", weather)
    monkeypatch.setattr(main, "_snow_report_safe", snow)
    monkeypatch.setattr(aemet_open_data, "fetch_aemet_station_inventory", aemet)
    monkeypatch.setattr(main, "load_source_evidence", persisted_evidence)

    response = TestClient(main.app).get("/api/prediction/fusion?resort=formigal&mode=open_meteo")

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["status"] == "PARTIAL"
    assert payload["prediction_status"] == "UNAVAILABLE"
    assert payload["prediction"] is None
    assert payload["weather_forecast_status"] == "UNAVAILABLE"
    assert "RuntimeError" in payload["prediction_reason"]

