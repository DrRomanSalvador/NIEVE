import json

import pytest

from app.public_sources import load_public_source_catalog, public_source_summary


def test_public_source_catalog_loads_unique_sources_with_provenance_limits():
    payload = load_public_source_catalog()
    summary = public_source_summary(payload)
    assert summary["total_sources"] >= 10
    assert summary["status_counts"]["LISTA_SIN_CLAVE"] == 1
    assert summary["status_counts"]["DISCOVERED"] == summary["total_sources"] - 1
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
    assert payload["status_counts"]["LISTA_SIN_CLAVE"] == 1
    assert payload["status_counts"]["DISCOVERED"] == payload["total_sources"] - 1
    assert payload["notice"].startswith("Public availability")
    assert any(item["id"] == "CHE_ERHIN" for item in payload["sources"])
    assert any(item["id"] == "ICEARAGON_IGEAR" for item in payload["sources"])
    assert any(item["id"] == "CNIG_MDT05" for item in payload["sources"])
    assert any(item["id"] == "ICEARAGON_OMA_SKISTATIONS" for item in payload["sources"])
    assert any(item["id"] == "CHE_ERHIN" and "FREE_REUSE_WITH_MITECO_ATTRIBUTION_CONFIRMED_FOR_ERHIN_GIS" == item["license_status"] for item in payload["sources"])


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


def test_clms_hr_wsi_odata_catalogue_and_download_gate_are_registered():
    from app.public_sources import load_public_source_catalog

    payload = load_public_source_catalog()
    source = next(item for item in payload["sources"] if item["id"] == "COPERNICUS_CLMS_HR_WSI")
    assert source["status"] == "LISTA_SIN_CLAVE"
    assert source["catalogue_endpoint"] == "https://catalogue.dataspace.copernicus.eu/odata/v1/Products"
    assert source["catalogue_api_status"] == "METADATA_SEARCH_IMPLEMENTED_NO_CREDENTIALS_REQUIRED"
    dataset_ids = {item.get("odata_dataset_id") for item in source["products"]}
    assert "clms_wsi_fractional-snow-cover_europe_utm_20m_daily_v2" in dataset_ids
    assert "clms_wsi_snow-phenology-s1-s2_europe_utm_60m_yearly_v1" in dataset_ids
    assert source["download_status"] == "LISTA_SIN_CLAVE"


def test_clms_source_registry_distinguishes_public_csv_index_from_authenticated_rasters():
    from app.public_sources import load_public_source_catalog

    payload = load_public_source_catalog()
    source = next(item for item in payload["sources"] if item["id"] == "COPERNICUS_CLMS_HR_WSI")
    assert source["csv_catalogue_endpoint"] == "https://api.csv.dataspace.copernicus.eu/odata/v1/Csvs"
    assert source["csv_catalogue_status"] == "PUBLIC_METADATA_INDEX_NO_AUTHENTICATION_REQUIRED"
    assert source["raster_download_requires_auth"] is True
    assert source["raster_download_status"] == "LISTA_SIN_CLAVE"


def test_official_miteco_erhin_sources_are_registered_with_distinct_support():
    from app.public_sources import load_public_source_catalog

    payload = load_public_source_catalog()
    gis = next(item for item in payload["sources"] if item["id"] == "MITECO_ERHIN_GIS")
    weekly = next(item for item in payload["sources"] if item["id"] == "MITECO_ERHIN_EBRO_BHS_2025_2026")
    assert gis["license_status"] == "FREE_REUSE_WITH_MITECO_ATTRIBUTION_CONFIRMED"
    assert "2022-03-02" in gis["cadence"]
    assert "WMS" in gis["protocol"]
    assert weekly["class"] == ["BASIN_SCALE_ASTER_HYDROLOGICAL_MODEL", "HISTORICAL_BASIN_SNOW_MODEL_OUTPUT", "WEEKLY_HYDROLOGICAL_REPORT"]
    assert weekly["commercial_use"].startswith("No bulk redistribution")
    assert "Gállego" in weekly["coverage"]


def test_icearagon_wfs_catalogue_is_registered_as_official_discovery_not_verified_piste_gis():
    from app.public_sources import load_public_source_catalog

    payload = load_public_source_catalog()
    source = next(item for item in payload["sources"] if item["id"] == "ICEARAGON_WFS_CATALOGUE")
    assert source["status"] == "DISCOVERED"
    assert source["class"] == ["OFFICIAL_GIS_CATALOGUE"]
    assert "do not prove a layer contains ski pistes" in " ".join(source["limits"])



def test_icearagon_official_wcs_wms_atom_catalogue_is_registered_without_claiming_downloads():
    payload = load_public_source_catalog()
    source = next(item for item in payload["sources"] if item["id"] == "ICEARAGON_IGEAR_OFFICIAL_RASTER_SERVICES")
    assert source["status"] == "DISCOVERED"
    assert "WCS 1.0.0" in source["protocol"]
    assert "MDT 5 m" in source["resolution"]
    assert "OFFICIAL_PUBLIC_ACCESS_REUSE_TERMS_TO_VALIDATE_PER_DATASET" == source["license_status"]
    assert "does not download" in " ".join(source["limits"])


def test_miteco_historical_archive_and_vafn_graph_provenance_are_registered():
    from app.public_sources import load_public_source_catalog

    payload = load_public_source_catalog()
    archive = next(item for item in payload["sources"] if item["id"] == "MITECO_ERHIN_HISTORICAL_REPORT_ARCHIVE_2018_2026")
    chart = next(item for item in payload["sources"] if item["id"] == "MITECO_ERHIN_PYRENEES_VAFN_1987_2021_GRAPH")
    assert "2018-2019" in archive["coverage"]
    assert "2025-2026" in archive["coverage"]
    assert "ZIP" in archive["protocol"] and "PDF" in archive["protocol"]
    assert chart["class"] == ["HISTORICAL_BASIN_SNOW_MODEL_OUTPUT", "FIELD_MEASUREMENT_DERIVED_SERIES"]
    assert any("no numerical values have been digitized" in item for item in chart["limits"])


def test_miteco_legacy_compendium_and_2010_aster_report_are_registered_as_references():
    from app.public_sources import load_public_source_catalog

    payload = load_public_source_catalog()
    sources = {item["id"]: item for item in payload["sources"]}
    assert "1984-2008" in sources["MITECO_ERHIN_BOOK_1984_2008"]["coverage"]
    assert "31 March 2010" in sources["MITECO_ERHIN_REPORT_2010_03_31"]["coverage"]
    legacy = sources["MITECO_ERHIN_WEEKLY_ARCHIVE_2011_2014"]
    assert legacy["status"] == "DISCOVERED"
    assert "not yet resolved" in " ".join(legacy["limits"]) or "not been resolved" in " ".join(legacy["limits"])


def test_miteco_official_gis_registry_includes_glaciers_and_eight_download_links():
    from app.public_sources import load_public_source_catalog

    payload = load_public_source_catalog()
    source = next(item for item in payload["sources"] if item["id"] == "MITECO_ERHIN_GIS")
    assert len(source["official_downloads"]) == 8
    assert "OFFICIAL_GLACIER_GIS" in source["class"]
    assert "Spanish Pyrenees glaciers" in source["coverage"]


def test_pae_2012_national_vafn_source_is_not_misclassified_as_pyrenees_measurement():
    from app.public_sources import load_public_source_catalog

    payload = load_public_source_catalog()
    source = next(item for item in payload["sources"] if item["id"] == "MITECO_ERHIN_NATIONAL_VAFN_SNAPSHOTS_2011_2013")
    assert source["class"] == ["NATIONAL_SCALE_HYDROLOGICAL_MODEL_OUTPUT"]
    assert "not Pyrenees-only" in " ".join(source["limits"])
    assert "national aggregate" in source["resolution"].casefold()
