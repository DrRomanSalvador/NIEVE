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
    assert all(row["elevation_status"] == "unverified_sector_proxy_not_piste_survey" for row in rows)
    assert all(row["elevation_source"] is None for row in rows)
    assert all(row["geometry_status"] == "not_available" for row in rows)


def test_metadata_endpoint_states_current_integration_boundaries():
    response = client.get("/api/metadata")
    assert response.status_code == 200
    metadata = response.json()
    assert metadata["catalog_count"] == 147
    assert metadata["operational_status"] == "unknown_no_official_feed"
    assert metadata["ingestion"] == "contracts_only_no_external_source_connected"
