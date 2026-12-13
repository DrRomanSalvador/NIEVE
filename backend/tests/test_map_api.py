import os
from pathlib import Path

os.environ.setdefault("FRONTEND_DIR", str(Path(__file__).resolve().parents[2] / "frontend"))

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_map_config_fails_closed_without_a_packaged_pmtiles_asset():
    response = client.get("/api/v1/map/config")
    assert response.status_code == 200
    payload = response.json()
    assert payload["api_version"] == "v1"
    assert payload["demo_mode"] in (True, False)
    assert payload["base_map"]["format"] == "pmtiles"
    assert payload["base_map"]["status"] == "unavailable"
    assert payload["base_map"]["url"] is None
    assert payload["base_map"]["bbox"] is None
    assert payload["base_map"]["license"] == "ODbL-1.0"
    assert "OpenStreetMap contributors" in payload["base_map"]["attribution"]
    assert set(payload["evidence_classes"]) == {
        "MODELADO", "SATELITE", "MEDIDA_ESTACION_PUBLICA",
        "MEDIDA_ESTACION_CLIENTE", "OSM", "FIXTURE",
    }
    assert payload["disclaimer"]


def test_map_pistes_returns_empty_geojson_when_no_approved_geometry_is_available():
    response = client.get("/api/v1/map/pistes?resort=formigal")
    assert response.status_code == 200
    payload = response.json()
    assert payload["type"] == "FeatureCollection"
    assert payload["features"] == []
    assert payload["meta"]["status"] == "no_geometry"
    assert payload["meta"]["reason"] == "no_approved_public_geometry_dataset"
    assert payload["meta"]["resort"] == "formigal"
    assert set(payload["meta"]["required_feature_properties"]) == {
        "provenance", "license", "fetched_at", "sha256",
        "geometry_status", "positional_accuracy_m",
    }


def test_map_sectors_returns_empty_geojson_without_inventing_time_series():
    for horizon in ("24h", "48h", "72h", "7d", "14d"):
        response = client.get(f"/api/v1/map/sectors?horizon={horizon}")
        assert response.status_code == 200
        payload = response.json()
        assert payload["type"] == "FeatureCollection"
        assert payload["features"] == []
        assert payload["meta"]["status"] == "no_data"
        assert payload["meta"]["horizon"] == horizon
        assert payload["meta"]["evidence_class"] == "MODELADO"


def test_map_sectors_rejects_unsupported_horizon():
    response = client.get("/api/v1/map/sectors?horizon=30d")
    assert response.status_code == 422
