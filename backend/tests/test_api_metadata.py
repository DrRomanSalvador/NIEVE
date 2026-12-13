import os
from pathlib import Path

os.environ.setdefault("FRONTEND_DIR", str(Path(__file__).resolve().parents[2] / "frontend"))

from fastapi.testclient import TestClient

from app.main import app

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
    assert metadata["operational_status"] == "unknown_no_official_feed"
    assert metadata["ingestion"] == "open_meteo_forecasts_and_fresh_aramon_sector_depths_persisted_idempotently"
