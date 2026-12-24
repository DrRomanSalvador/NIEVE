import json

import pytest

from app.public_sources import load_public_source_catalog, public_source_summary


def test_public_source_catalog_loads_unique_sources_with_provenance_limits():
    payload = load_public_source_catalog()
    summary = public_source_summary(payload)
    assert summary["total_sources"] >= 10
    assert sum(summary["status_counts"].values()) == summary["total_sources"]
    assert summary["status_counts"].get("LISTA_SIN_CLAVE", 0) == 1
    assert all(item["owner"] and item["url"] and item["limits"] for item in summary["sources"])


def test_public_source_catalog_rejects_duplicate_ids(monkeypatch, tmp_path):
    import app.public_sources as module

    duplicate = {
        "schema_version": "1.0",
        "sources": [
            {"id": "same", "name": "A", "owner": "X", "class": ["WEATHER_OBSERVATION"],
             "url": "https://example.test", "coverage": "x", "access": "x", "resolution": "x",
             "cadence": "x", "license_status": "pending", "commercial_use": "pending",
             "status": "DISCOVERED", "limits": ["not piste depth"]},
            {"id": "same", "name": "B", "owner": "Y", "class": ["WEATHER_OBSERVATION"],
             "url": "https://example.test", "coverage": "x", "access": "x", "resolution": "x",
             "cadence": "x", "license_status": "pending", "commercial_use": "pending",
             "status": "DISCOVERED", "limits": ["not piste depth"]}
        ]
    }
    registry = tmp_path / "registry.json"
    registry.write_text(json.dumps(duplicate), encoding="utf-8")
    monkeypatch.setattr(module, "REGISTRY_PATH", registry)
    with pytest.raises(RuntimeError, match="duplicate_or_invalid_id"):
        module.load_public_source_catalog()


def test_public_source_catalog_rejects_missing_limitations(monkeypatch, tmp_path):
    import app.public_sources as module

    payload = {
        "schema_version": "1.0",
        "sources": [{"id": "a", "name": "A", "owner": "X", "class": ["WEATHER_OBSERVATION"],
                     "url": "https://example.test", "coverage": "x", "access": "x", "resolution": "x",
                     "cadence": "x", "license_status": "pending", "commercial_use": "pending",
                     "status": "DISCOVERED", "limits": []}]
    }
    registry = tmp_path / "registry.json"
    registry.write_text(json.dumps(payload), encoding="utf-8")
    monkeypatch.setattr(module, "REGISTRY_PATH", registry)
    with pytest.raises(RuntimeError, match="limits_required"):
        module.load_public_source_catalog()


def test_public_source_catalog_api_is_read_only_and_exposes_provenance():
    from fastapi.testclient import TestClient
    from app.main import app

    response = TestClient(app).get("/api/v1/sources/public")
    assert response.status_code == 200
    payload = response.json()
    assert payload["total_sources"] >= 8
    assert sum(payload["status_counts"].values()) == payload["total_sources"]
    assert payload["status_counts"]["LISTA_SIN_CLAVE"] == 1
    assert payload["status_counts"]["DISCOVERED"] >= 1
    assert payload["status_counts"]["ACTIVE"] >= 2
    assert payload["status_counts"]["SCHEMA_VALIDATED"] == 1
    assert payload["notice"].startswith("Public availability")
    assert any(item["id"] == "CHE_ERHIN" for item in payload["sources"])
    assert any(item["id"] == "ICEARAGON_IGEAR" for item in payload["sources"])
    assert any(item["id"] == "CNIG_MDT05" for item in payload["sources"])
    assert any(item["id"] == "ICEARAGON_OMA_SKISTATIONS" for item in payload["sources"])
    open_meteo = next(item for item in payload["sources"] if item["id"] == "OPEN_METEO_FREE_FORECAST_API")
    assert "NONCOMMERCIAL_ONLY" in open_meteo["license_status"]
    assert "non-commercial" in open_meteo["commercial_use"]
    assert "customer-api.open-meteo.com" in open_meteo["access"]
    assert any(item["id"] == "OPEN_METEO_ARCHIVED_FORECASTS" for item in payload["sources"])
    assert any(item["id"] == "CHE_ERHIN" and "FREE_REUSE_WITH_MITECO_ATTRIBUTION_CONFIRMED_FOR_ERHIN_GIS" == item["license_status"] for item in payload["sources"])
    metno = next(item for item in payload["sources"] if item["id"] == "MET_NO_LOCATIONFORECAST")
    assert metno["status"] == "ACTIVE"
    assert metno["state"] == "LIVE"
    assert metno["runtime_evidence"]["resorts"][0]["timeseries_count"] == 90
    assert metno["runtime_evidence"]["resorts"][1]["timeseries_count"] == 90
    assert len(metno["runtime_evidence"]["resorts"][0]["payload_sha256"]) == 64
    assert len(metno["runtime_evidence"]["resorts"][1]["payload_sha256"]) == 64


def test_copernicus_snow_products_have_verified_collection_ids_and_resolution_limits():
    from app.public_sources import load_public_source_catalog

    payload = load_public_source_catalog()
    source = next(item for item in payload["sources"] if item["id"] == "COPERNICUS_CLMS_HR_WSI")
    products = {item["id"]: item for item in source["products"]}
    assert products["FSC_EUROPE_20M_DAILY_V2"]["collection_id"] == "2bb9974a-0eb8-484d-adf1-20cc307021b6"
    assert products["SWS_EUROPE_HIGH_MOUNTAINS_60M_DAILY_V2"]["resolution_m"] == 60
    assert products["SWE_NORTHERN_HEMISPHERE_5KM_V2"]["resolution_m"] == 5000
    assert "must not be used for individual piste depth" in " ".join(source["limits"])


def test_mapa_nieve_archive_is_registered_as_public_but_rights_gated():
    from app.public_sources import load_public_source_catalog

    payload = load_public_source_catalog()
    source = next(item for item in payload["sources"] if item["id"] == "MAPA_NIEVE_ARCHIVE")
    assert source["status"] == "DISCOVERED"
    assert "REUSE_RIGHTS_TO_VALIDATE" in source["license_status"]


def test_mapa_erhin_basin_historicals_are_separately_classified_as_model_outputs():
    from app.public_sources import load_public_source_catalog

    payload = load_public_source_catalog()
    source = next(item for item in payload["sources"] if item["id"] == "MAPA_ERHIN_BASIN_HISTORICALS")
    assert source["class"] == ["BASIN_SCALE_MODEL_OUTPUT", "HISTORICAL_SNOW_COVER", "FIELD_MEASUREMENT_REPORTS"]
    assert source["status"] == "DISCOVERED"
    assert "REUSE_RIGHTS_TO_VALIDATE" in source["license_status"]


def test_miteco_sources_keep_distinct_cartography_and_modelled_report_semantics():
    payload = load_public_source_catalog()
    gis = next(item for item in payload["sources"] if item["id"] == "MITECO_ERHIN_GIS")
    reports = next(item for item in payload["sources"] if item["id"] == "MITECO_ERHIN_EBRO_BHS")
    assert gis["status"] == "DISCOVERED"
    assert "OFFICIAL_GLACIER_GIS" in gis["class"]
    assert len(gis["downloads"]) == 8
    assert {item["format"] for item in gis["downloads"]} == {"SHP", "GML INSPIRE"}
    assert "not current snow-depth measurements" in " ".join(gis["limits"])
    assert reports["status"] == "DISCOVERED"
    assert reports["commercial_use"].startswith("No bulk redistribution")
    assert "BASIN_SCALE_ASTER_HYDROLOGICAL_MODEL" in reports["class"]


def test_clms_hr_wsi_catalogue_is_available_but_raster_download_is_gated():
    payload = load_public_source_catalog()
    source = next(item for item in payload["sources"] if item["id"] == "COPERNICUS_CLMS_HR_WSI")
    assert source["status"] == "LISTA_SIN_CLAVE"
    assert source["catalogue_endpoint"] == "https://catalogue.dataspace.copernicus.eu/odata/v1/Products"
    assert source["catalogue_api_status"] == "METADATA_SEARCH_IMPLEMENTED_NO_CREDENTIALS_REQUIRED"
    assert source["download_status"] == "LISTA_SIN_CLAVE"
    assert "CDSE_ACCOUNT_AND_ACCESS_TOKEN_FOR_RASTER_DOWNLOAD" in source["gates"]


def test_miteco_historical_vafn_chart_and_2011_2014_archive_are_registered_without_fabricated_values():
    payload = load_public_source_catalog()
    vafn = next(item for item in payload["sources"] if item["id"] == "MITECO_ERHIN_VAFN_PYRENEES_1987_2021")
    archive = next(item for item in payload["sources"] if item["id"] == "MITECO_ERHIN_WEEKLY_ARCHIVE_2011_2014")
    national = next(item for item in payload["sources"] if item["id"] == "MITECO_ERHIN_NATIONAL_VAFN_SNAPSHOTS_2011_2013")
    assert vafn["status"] == "DISCOVERED"
    assert "chart" in " ".join(vafn["limits"]).lower()
    assert "No exact annual values are digitized" in " ".join(vafn["limits"])
    assert archive["status"] == "DISCOVERED"
    assert "direct PDF/ZIP links are discovered on demand" in archive["access"]
    assert "not piste-level measurements" in " ".join(archive["limits"])
    assert national["status"] == "SCHEMA_VALIDATED"
    assert national["resolution"].startswith("National aggregate")


def test_miteco_four_decade_erhin_historical_documents_are_registered_as_unparsed_sources():
    payload = load_public_source_catalog()
    book = next(item for item in payload["sources"] if item["id"] == "MITECO_ERHIN_BOOK_1984_2008")
    report = next(item for item in payload["sources"] if item["id"] == "MITECO_ERHIN_REPORT_2010_03_31")
    assert book["status"] == "DISCOVERED"
    assert "1984-2008" in book["coverage"]
    assert "not a normalized machine-readable time-series dataset" in " ".join(book["limits"])
    assert report["status"] == "DISCOVERED"
    assert "ASTER model outputs are not direct snow-depth measurements" in " ".join(report["limits"])



def test_icearagon_wcs_wms_atom_catalogue_is_registered_with_dataset_licence_gate():
    payload = load_public_source_catalog()
    source = next(item for item in payload["sources"] if item["id"] == "ICEARAGON_IGEAR_OFFICIAL_RASTER_SERVICES")
    assert source["status"] == "DISCOVERED"
    assert "WCS 1.0.0" in source["protocol"]
    assert "MDT 5 m" in source["resolution"]
    assert source["license_status"] == "OFFICIAL_PUBLIC_ACCESS_REUSE_TERMS_TO_VALIDATE_PER_DATASET"
    assert any("does not download" in limit for limit in source["limits"])
