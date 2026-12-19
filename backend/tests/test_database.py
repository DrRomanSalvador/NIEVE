import os
from pathlib import Path

os.environ.setdefault("FRONTEND_DIR", str(Path(__file__).resolve().parents[2] / "frontend"))

from fastapi.testclient import TestClient

from app.main import app
from app import main, db

client = TestClient(app)


def test_catalog_api_exposes_provenance_without_claiming_verified_elevations():
    response = client.get("/api/pistes?resort=formigal")
    assert response.status_code == 200
    rows = response.json()
    assert len(rows) == 101
    assert all(row["name_source"].startswith("Aramon public") for row in rows)
    assert all(row["difficulty_source"].startswith("Aramon public") for row in rows)
    assert all(row["elevation_status"] == "unverified_proxy" for row in rows)
    assert all(row["cota_max_m"] is None and row["cota_min_m"] is None for row in rows)
    assert all(row["length_m"] is None for row in rows)
    assert all(row["legacy_model_altitude_proxy_status"] == "unverified_internal_proxy_not_for_display" for row in rows)
    assert all(row["geometry_status"] == "unverified_proxy" for row in rows)
    assert all(row["geometry_geojson"] is None for row in rows)


def test_metadata_endpoint_states_current_integration_boundaries():
    response = client.get("/api/metadata")
    assert response.status_code == 200
    metadata = response.json()
    assert metadata["catalog_count"] == 147
    assert metadata["catalog_count_by_resort"] == {"formigal": 101, "panticosa": 46}
    assert metadata["scope"] == ["formigal", "panticosa"]
    assert metadata["operational_status"] == "official_aemet_meteoalerta_feed_endpoint_configured; aramon_live_piste_status_not_ingested"
    assert metadata["ingestion"] == "aemet_hourly_station_observations_and_regional_daily_mountain_forecast; no Open-Meteo Free or Customer API in commercial mode"



def test_pistes_exposes_explicit_unverified_geospatial_provenance(monkeypatch):
    async def no_db(_ids=None):
        return {}

    monkeypatch.setattr(main, "get_piste_geospatial", no_db)
    response = TestClient(main.app).get("/api/pistes?resort=formigal")
    assert response.status_code == 200
    assert response.json()
    item = response.json()[0]
    assert item["cota_max_m"] is None
    assert item["cota_min_m"] is None
    assert item["length_m"] is None
    assert item["geometry_geojson"] is None
    assert item["provenance_status"] == "unverified_proxy"


def test_prediction_exposes_null_geospatial_fields_when_unverified(monkeypatch):
    async def no_db(_ids=None):
        return {}

    async def fake_weather(_resort, _mode):
        return {"data": [], "metadata": {"source": "synthetic_demo", "synthetic": True}}

    async def fake_snow():
        return {"status": "source_unavailable", "observations": {}}

    async def fake_result(_piste, _weather, _snow=None):
        return {"test": True}

    async def no_persist(*_args, **_kwargs):
        return False

    monkeypatch.setattr(main, "get_piste_geospatial", no_db)
    monkeypatch.setattr(main, "_weather", fake_weather)
    monkeypatch.setattr(main, "_snow_report_safe", fake_snow)
    monkeypatch.setattr(main, "_result", fake_result)
    monkeypatch.setattr(main, "persist_predictions", no_persist)
    response = TestClient(main.app).get("/api/predictions/for-001?mode=demo")
    assert response.status_code == 200
    geo = response.json()["piste_geospatial"]
    assert geo["geometry_geojson"] is None
    assert geo["cota_max_m"] is None
    assert geo["geometry_status"] == "unverified_proxy"
