"""Regression tests for the public scientific-evidence and release claims.

These tests protect documentation semantics only. They do not establish DATA_READY,
forecast skill, calibration, or scientific validation.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def read(relative_path: str) -> str:
    return (ROOT / relative_path).read_text(encoding="utf-8")


def test_scientific_gate_checkpoint_keeps_unmet_gates_explicit():
    status = read("docs/SCIENCE_EXECUTION_PLAN.md")
    plan = json.loads(read("data/SCIENCE_VALIDATION_PLAN.json"))
    assert plan["release_status"] == "NOT_SCIENTIFICALLY_VALIDATED"
    assert all(item["current_status"] == "NOT_VALIDATED" for item in plan["targets"].values())
    assert all(stage["status"] == "BLOCKED" for stage in plan["execution_stages"] if stage["id"] in {"S1", "S2", "S3", "S4", "S5", "S6"})
    for marker in ("NOT_SCIENTIFICALLY_VALIDATED", "NO_EVALUABLE", "Formigal", "Panticosa"):
        assert marker.casefold() in status.casefold()


def test_ecmwf_archive_is_not_misrepresented_as_observation_validation():
    plan = json.loads(read("data/SCIENCE_VALIDATION_PLAN.json"))
    readme = read("README.md")
    assert plan["database_snapshot"]["nwp_forecast_run"] == 12
    assert plan["database_snapshot"]["nwp_forecast_value"] == 2232
    assert plan["database_snapshot"]["normalized_observation"] == 0
    assert plan["database_snapshot"]["piste_prediction"] == 0
    assert "12 ejecuciones NWP" in readme
    assert "2.232 valores" in readme
    assert "siguen en cero las observaciones normalizadas" in readme


def test_official_inventory_and_sensor_existence_are_not_claimed_as_ingested_series():
    plan = json.loads(read("data/SCIENCE_VALIDATION_PLAN.json"))
    sources = {item["id"]: item for item in plan["current_integrations"]}
    guide = read("docs/GUIA_USUARIO_ES.md")
    assert sources["AEMET_STATION_OBSERVATIONS"]["state"] == "UNAVAILABLE"
    assert sources["SAIH_EBRO_TELENIVOMETERS"]["state"] == "DEGRADED_ZERO_READINGS"
    assert sources["ICEARAGON_IGEAR"]["state"] == "SERVICE_DISCOVERY_ONLY"
    assert "no está ingerido en la aplicación" in guide
    assert "no que la serie histórica esté abierta, descargada o validada" in guide


def test_sales_assets_separate_nieveops_from_snow_predictor_validation():
    sales = read("docs/SALES_DECK_8_SLIDES.md")
    one_pager = read("docs/ONE_PAGER_STATION_PILOT.md")
    commercial = read("docs/COMMERCIAL_MVP_0.6.1.md")
    for text in (sales, one_pager, commercial):
        assert "no está calibrado" in text.casefold() or "no calibrado" in text.casefold()
        assert "backtest" in text.casefold()
        assert "Panticosa" in text
    assert "NieveOps está desplegado" in sales or "NieveOps" in commercial


def test_validation_contract_separates_depth_swe_and_fractional_cover():
    contract = read("docs/agent/P1_VALIDATION_CONTRACT.yaml")
    assert "snow_depth" in contract
    assert "snow_water_equivalent" in contract
    assert "fractional_snow_cover" in contract
    assert "no_reanalysis_as_archived_forecast: true" in contract
    assert "no_synthetic_observation_as_validation: true" in contract


def test_synthetic_demo_data_cannot_satisfy_scientific_or_commercial_gates():
    manifest = read("data/MANIFEST.yaml")
    contract = read("docs/agent/P1_VALIDATION_CONTRACT.yaml")
    assert "UI_DEMO_AND_ENGINEERING_FIXTURES_ONLY" in manifest
    assert "SIMULATED_NOT_OBSERVED" in manifest
    assert "training_labels, calibration_targets, backtest_observations" in manifest
    assert "independent_validation" in manifest
    assert "Synthetic fixtures never satisfy this gate" in manifest
    assert "synthetic_data_counts_as_validation: false" in contract
    assert "no_synthetic_observation_as_validation: true" in contract


def test_clms_swe_product_is_never_misclassified_as_independent_ground_truth():
    manifest = read("data/MANIFEST.yaml")
    registry = read("data/SOURCES_REGISTRY.yaml")
    assert "clms_swe_northern_hemisphere_5km_daily_v2" in manifest
    assert "remote_sensing_derived_swe" in manifest
    assert "not field ground truth" in manifest
    assert "COPERNICUS_CLMS_SWE_NH_5KM_V2" in registry
    assert "independent ground truth" in registry
    assert "predictor-validation target" in registry


def test_miteco_reuse_permission_is_scoped_to_cartography_not_sensor_series():
    registry = read("data/SOURCES_REGISTRY.yaml")
    manifest = read("data/MANIFEST.yaml")
    assert "ERHIN_CARTOGRAPHY_FREE_REUSE_WITH_ATTRIBUTION_CONFIRMED_REPORT_TERMS_SEPARATE" in registry
    assert "field-report tables, sensor time series and other ERHIN products retain separate terms" in registry
    assert "miteco_erhin_geospatial_inventory" in manifest
    assert "Free use and reuse permitted by MITECO with attribution" in manifest
    assert "not a snow observation or piste-level measurement" in manifest


def test_clms_sce_500m_is_fractional_cover_not_depth_or_ground_truth():
    manifest = read("data/MANIFEST.yaml")
    registry = read("data/SOURCES_REGISTRY.yaml")
    assert "clms_sce_europe_500m_daily_v1" in manifest
    assert "satellite_fractional_snow_cover" in manifest
    assert "not field ground truth" in manifest
    assert "pre-operational status" in manifest
    assert "COPERNICUS_CLMS_SCE_EUROPE_500M_DAILY_V1" in registry
    assert "Not independent field ground truth" in registry
    assert "piste-level snow-state claims" in registry


def test_open_meteo_free_hosted_api_is_not_misrepresented_as_commercially_licensed():
    registry = read("data/SOURCES_REGISTRY.yaml")
    runtime_registry = json.loads(read("data/SOURCES_REGISTRY.json"))
    from app.public_sources import load_public_source_catalog
    loaded_catalog = load_public_source_catalog()
    section = registry.split('id: "OPEN_METEO_ARCHIVED_FORECASTS"', 1)[1].split('  - id:', 1)[0]
    live_yaml = registry.split('id: "OPEN_METEO_FREE_FORECAST_API"', 1)[1].split('  - id:', 1)[0]
    assert "free hosted API" in section
    assert "non-commercial use" in section
    assert "paid subscription" in section
    assert "customer-api.open-meteo.com" in section
    assert "CC BY 4.0 governs API data but does not override" in section
    assert "AGPL-3.0" in section
    assert "non-commercial use only" in live_yaml
    assert "customer-api.open-meteo.com" in live_yaml

    sources = {source["id"]: source for source in runtime_registry["sources"]}
    assert runtime_registry["policy"]["open_meteo_free_hosted_api_noncommercial_only"] is True
    assert runtime_registry["policy"]["commercial_use_requires_verified_provider_terms"] is True
    live = sources["OPEN_METEO_FREE_FORECAST_API"]
    loaded_live = next(source for source in loaded_catalog["sources"] if source["id"] == "OPEN_METEO_FREE_FORECAST_API")
    assert loaded_live["commercial_use"] == live["commercial_use"]
    assert live["status"] == "ACTIVE"
    assert "NONCOMMERCIAL_ONLY" in live["license_status"]
    assert "non-commercial" in live["commercial_use"]
    assert "customer-api.open-meteo.com" in live["access"]
    for source_id in ("OPEN_METEO_CERRA_HISTORICAL_HINDCAST", "OPEN_METEO_ERA5_LAND_SNOW_DEPTH"):
        assert "NONCOMMERCIAL_ONLY" in sources[source_id]["license_status"]
        assert "free hosted Open-Meteo API endpoint is non-commercial only" in sources[source_id]["commercial_use"]
    assert "Underlying CERRA data" in sources["OPEN_METEO_CERRA_HISTORICAL_HINDCAST"]["commercial_use"]
    assert "Underlying ERA5-Land data" in sources["OPEN_METEO_ERA5_LAND_SNOW_DEPTH"]["commercial_use"]

def test_production_and_commercial_documents_preserve_open_meteo_license_boundary():
    registry = read("data/SOURCES_REGISTRY.yaml")
    gates = read("docs/agent/GATES.md")
    commercial = read("docs/COMMERCIAL_MVP_0.6.1.md")
    sales = read("docs/SALES_DECK_8_SLIDES.md")
    one_pager = read("docs/ONE_PAGER_STATION_PILOT.md")
    state = read("docs/agent/STATE.yaml")
    readme = read("README.md")
    assert "free hosted API" in registry
    assert "non-commercial use" in registry
    assert "commercial_forecast_configured=false" in gates
    assert "\\n" not in commercial
    assert "no existe licencia/clave comercial configurada" in commercial
    assert "licencia comercial" in sales
    assert "licencia comercial" in one_pager
    assert 'DATA_MODE: "public"' in state
    assert "OPEN_METEO_FREE_HOSTED_API_NONCOMMERCIAL_ONLY" in state
    assert "/api/v1/sources/public" in readme
    assert "persistencia `postgresql`" in readme
    assert "Arquitectura objetivo" in sales
    assert "Entregables tras superar los gates de validación" in sales
    assert "Arquitectura objetivo" in one_pager
    assert "Entregables tras superar los gates de validación" in one_pager
    assert "NWP_SCHEMA_MISSING" in state
    assert "NWP_SCHEMA_MISSING" in gates
    assert "NWP_SCHEMA_MISSING" in commercial
    assert 'current_sha: "30a6d1adda250a0b6d06b5bc1db8a2780f8f08c4"' in state
    assert 'id: "6535a73a-45a8-4815-a4c6-08111e6c820a"' in state
    assert "OPEN_METEO_FREE_FORECAST_API_PRESENT" in state
    assert "FIX_PENDING_PR138" not in state
    assert "OPEN_METEO_FREE_FORECAST_API" in readme
    assert "e63bca2e3eda7df7dcbb603bfd7a8893b4ba2b46" not in readme
    assert "e63bca2e3eda7df7dcbb603bfd7a8893b4ba2b46" not in commercial
    assert "no reemplaza el forecast basado en Open-Meteo" in commercial


def test_production_migration_blockers_and_owner_actions_are_explicit():
    runbook = read("docs/RUNBOOK_PRODUCTION_MIGRATION.md")
    owner_actions = read("docs/OWNER_ACTIONS.md")
    numbered_actions = [
        line for line in owner_actions.splitlines()
        if len(line) > 2 and line[0].isdigit() and line[1:3] == ". "
    ]
    assert len(numbered_actions) == 6
    assert "NWP_SCHEMA_MISSING" in runbook
    assert "20261215_001_nwp_forecasts.sql" in runbook
    assert "No ejecutar `python -m app.migrate apply`" in runbook
    assert "proxy TCP público" in runbook
    assert "no ejecuta DDL" in runbook
    assert "PR #137" in runbook
    assert "backup privado" in owner_actions
