import asyncio

from fastapi.testclient import TestClient

from app import main


def test_fusion_exposes_live_source_layers_without_promoting_unvalidated_data(monkeypatch):
    async def weather(*args):
        return {
            "data": [{"temperature_c": -2.0, "precip_mm": 0.0, "rain_mm": 0.0,
                      "snowfall_cm": 0.0, "radiation_wm2": 0.0}],
            "metadata": {"source": "fixture_weather", "synthetic": False},
        }

    async def snow():
        return {"source": "fixture_aramon", "status": "AVAILABLE",
                "freshness": "fresh", "observations": {}, "is_live": True}

    async def result(*args):
        return {"horizons": {"24h": {"snow_continuity_probability": 0.8}}}

    async def persist(*args, **kwargs):
        return None

    async def aemet_observations():
        return {"status": "ONLINE", "stations": {"panticosa": {"status": "AVAILABLE"}}}

    async def aemet_inventory():
        return {"status": "AVAILABLE", "stations": []}

    async def saih():
        return {"status": "AVAILABLE", "live_station_pages": {"stations": [{"station_id": "N004"}]},
                "historical_summary_only": {"source_id": "SAIH_EBRO_TELENIVOMETER_HISTORICAL_SUMMARIES"}}

    async def dem(resort):
        return {"status": "AVAILABLE", "source_id": "CNIG_MDT05",
                "terrain_features": {"status": "AVAILABLE"}}

    async def sentinel(resort):
        return {"status": "AVAILABLE", "source_id": "COPERNICUS_SENTINEL2",
                "snow_cover_fraction": 0.65, "measurement": "SNOW_COVER_FRACTION_NOT_SNOW_DEPTH"}

    async def erhin():
        return {"status": "AVAILABLE", "field_campaigns": {"campaigns": [{"id": "campaign-1"}]},
                "numeric_use": "HISTORICAL_CONTEXT_ONLY"}

    async def persisted_evidence(resort):
        return {"resort": resort, "sources": [
            {"id": "ECMWF_OPEN_DATA", "status": "AVAILABLE", "numeric_model_input": False}
        ], "pending_layers": []}

    monkeypatch.setenv("ENABLE_GEOPROCESSING_API", "false")
    monkeypatch.setattr(main, "_weather_for_request", weather)
    monkeypatch.setattr(main, "_snow_report_safe", snow)
    monkeypatch.setattr(main, "_result", result)
    monkeypatch.setattr(main, "persist_predictions", persist)
    monkeypatch.setattr(main, "build_normalized_observations", lambda *args: {})
    monkeypatch.setattr(main, "sector_observation", lambda *args: None)
    monkeypatch.setattr(main, "fetch_aemet_station_observations", aemet_observations)
    monkeypatch.setattr(main, "fetch_aemet_station_inventory", aemet_inventory)
    monkeypatch.setattr(main, "_fusion_saih_context", saih)
    monkeypatch.setattr(main, "_fusion_dem_for_resort", dem)
    monkeypatch.setattr(main, "_fusion_sentinel2_for_resort", sentinel)
    monkeypatch.setattr(main, "_fusion_erhin_context", erhin)
    monkeypatch.setattr(main, "load_source_evidence", persisted_evidence)

    response = TestClient(main.app).get(
        "/api/prediction/fusion?resort=panticosa&mode=open_meteo"
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["prediction_status"] == "EXPERIMENTAL"
    assert "synthetic, unobserved initial snowpack prior" in payload["prediction_reason"]
    assert payload["prediction"]["status"] == "EXPERIMENTAL"
    assert payload["prediction"]["piste_count"] > 0
    layers = {item["source_id"]: item for item in payload["evidence_layers"]}
    assert {
        "AEMET_HOURLY_STATION_OBSERVATIONS",
        "AEMET_OPEN_DATA_STATION_INVENTORY",
        "SAIH_TELENIVOMETER_LIVE_AND_HISTORICAL",
        "ERHIN_FIELD_AND_HISTORICAL_CONTEXT",
        "CNIG_MDT05_TERRAIN",
        "COPERNICUS_SENTINEL2_PROCESSED_SNOW_COVER",
        "PERSISTED_INDEPENDENT_SOURCE_EVIDENCE",
    } <= set(layers)
    assert payload["prediction_inputs_current_engine"] == [
        "hourly_weather_forecast", "synthetic_unobserved_initial_snowpack_prior"
    ]
    assert layers["PERSISTED_INDEPENDENT_SOURCE_EVIDENCE"]["payload"]["sources"][0]["id"] == "ECMWF_OPEN_DATA"
    assert layers["PERSISTED_INDEPENDENT_SOURCE_EVIDENCE"]["payload"]["sources"][0]["numeric_model_input"] is False
    assert "Sentinel-2 NDSI/SCL snow-cover fraction: processed raster evidence, not snow depth or SWE." in payload["not_yet_used_as_numerical_prediction_inputs"]
    assert any("ERHIN 2013-2014" in item for item in payload["limitations"])


def test_fusion_saih_context_uses_module_level_live_adapter(monkeypatch):
    async def live():
        return {"stations": [{"status": "AVAILABLE", "station_id": "N004"}]}

    monkeypatch.setattr(main, "fetch_saih_telenivometers", live)
    monkeypatch.setattr(
        main, "saih_telenivometer_historical_summary",
        lambda: {"status": "AVAILABLE", "stations": 1},
    )

    result = asyncio.run(main._fusion_saih_context())
    assert result["status"] == "AVAILABLE"
    assert result["live_station_pages"]["stations"][0]["station_id"] == "N004"
