from collections import Counter

import numpy as np
import pytest

from app.catalog import PISTES
from app.engine import (
    simulate, HORIZONS, MODEL_VERSION, partition_precipitation, _quantiles
)


def _weather(temp=-4.0, precip=0.0, rain=0.0, snow=0.0, radiation=0.0):
    return [{"temperature_c": temp, "precip_mm": precip, "rain_mm": rain,
             "snowfall_cm": snow, "radiation_wm2": radiation} for _ in range(336)]


def test_catalog_is_official_sector_inventory_and_scope():
    assert len(PISTES) == 147
    assert {p.resort for p in PISTES} == {"formigal", "panticosa"}
    counts = Counter((p.resort, p.sector) for p in PISTES)
    assert counts[("formigal", "Tres Hombres–Sextas")] == 22
    assert counts[("formigal", "Izas–Sarrios")] == 34
    assert counts[("formigal", "Anayet")] == 29
    assert counts[("formigal", "Portalet")] == 16
    assert counts[("panticosa", "Sabocos")] == 16
    assert counts[("panticosa", "Petrosos")] == 30
    assert all(p.length_m is None and p.synthetic_geometry for p in PISTES)


def test_five_horizons_and_operational_separation():
    result = simulate(PISTES[0], _weather(), 120)
    assert set(result["horizons"]) == set(HORIZONS)
    assert result["model_version"] == MODEL_VERSION == "0.6.0"
    assert result["operational_open_probability"] is None
    assert result["operational_status"] == "unknown_no_official_feed"
    for horizon in result["horizons"].values():
        assert 0 <= horizon["physical_continuity_probability"] <= 1
        assert 0 <= horizon["ros_risk_probability"] <= 1
        for key in ("swe_mm", "ice_swe_mm", "retained_liquid_water_mm", "snow_depth_cm"):
            q = horizon[key]
            assert 0 <= q["p10"] <= q["p50"] <= q["p90"]
            assert np.all(np.isfinite(list(q.values())))


def test_rain_on_snow_risk_rises_under_warm_rain():
    piste = PISTES[0]
    dry = simulate(piste, _weather(temp=-2), 160)
    wet = simulate(piste, _weather(temp=3, precip=8, rain=8, radiation=80), 160)
    assert wet["horizons"]["24h"]["ros_risk_probability"] > dry["horizons"]["24h"]["ros_risk_probability"]


@pytest.mark.parametrize("precip,rain,snow", [
    (10.0, 7.0, 20.0), (1.0, 4.0, 0.0), (25.0, 0.0, 0.0),
    (0.0, 0.0, 10.0), (0.0, 8.0, 0.0),
])
def test_precipitation_partition_is_nonnegative_and_mass_bounded(precip, rain, snow):
    temperature = np.array([-8.0, -2.0, 0.0, 3.0, 8.0])
    solid, liquid = partition_precipitation(precip, rain, snow, temperature)
    assert np.all(solid >= 0)
    assert np.all(liquid >= 0)
    expected_total = precip if precip > 0 else snow
    assert np.allclose(solid + liquid, expected_total)
    if precip > 0:
        assert np.all(liquid >= min(rain, precip) - 1e-10)


def test_partition_accepts_scalar_temperature():
    solid, liquid = partition_precipitation(10, 4, 0, 2.0)
    assert np.ndim(solid) == 0
    assert float(solid + liquid) == pytest.approx(10.0)


def test_quantiles_are_ordered_and_reject_invalid_ensembles():
    assert _quantiles([4, 1, 3, 2]) == {"p10": 1.3, "p50": 2.5, "p90": 3.7}
    with pytest.raises(ValueError):
        _quantiles([])
    with pytest.raises(ValueError):
        _quantiles([1.0, np.nan])


def test_simulation_is_reproducible_for_fixed_seed():
    a = simulate(PISTES[0], _weather(temp=1, precip=2, rain=1, snow=1), 120, seed=91)
    b = simulate(PISTES[0], _weather(temp=1, precip=2, rain=1, snow=1), 120, seed=91)
    assert a == b


def test_retained_liquid_water_respects_capacity():
    result = simulate(PISTES[0], _weather(temp=2, precip=6, rain=6, radiation=100), 200)
    horizon = result["horizons"]["24h"]
    # Retention is bounded member-by-member by 5% of ice SWE; monotone quantiles
    # preserve the same bound at corresponding quantiles.
    assert horizon["retained_liquid_water_mm"]["p90"] <= 0.05 * horizon["ice_swe_mm"]["p90"] + 1e-8
    assert horizon["liquid_water_drainage_mm"]["p50"] >= 0


def test_invalid_weather_length_fails_explicitly():
    with pytest.raises(ValueError, match="336 hourly steps"):
        simulate(PISTES[0], _weather()[:24], 100)


@pytest.mark.parametrize("mutation,match", [
    (lambda row: row.pop("rain_mm"), "missing required fields"),
    (lambda row: row.update(temperature_c=float("nan")), "finite number"),
    (lambda row: row.update(precip_mm=-1), "cannot be negative"),
    (lambda row: row.update(radiation_wm2=float("inf")), "finite number"),
])
def test_invalid_weather_values_fail_explicitly(mutation, match):
    weather = _weather()
    mutation(weather[0])
    with pytest.raises(ValueError, match=match):
        simulate(PISTES[0], weather, 100)


def test_invalid_member_count_fails_instead_of_silently_clamping_to_minimum():
    with pytest.raises(ValueError, match="members must be positive"):
        simulate(PISTES[0], _weather(), 0)


def test_output_marks_all_estimates_unvalidated():
    result = simulate(PISTES[0], _weather(), 100)
    for horizon in result["horizons"].values():
        assert horizon["confidence"] == "low_unvalidated"
        assert "synthetic_initial_swe" in horizon["uncertainty_drivers"]
    assert result["initial_swe_status"] == "synthetic_unobserved_prior"



def test_catalog_marks_elevation_and_geometry_as_unverified_or_missing():
    assert all(p.elevation_status == "unverified_sector_proxy" for p in PISTES)
    assert all(p.geometry_status == "not_available" for p in PISTES)
    assert all(p.name_source == "aramon_public_snow_report" for p in PISTES)
    assert all(p.difficulty_source == "aramon_public_snow_report" for p in PISTES)



def test_api_metadata_and_catalogue_do_not_publish_unverified_altitudes():
    from fastapi.testclient import TestClient
    from app.main import app

    client = TestClient(app)
    metadata = client.get("/api/metadata").json()
    assert metadata["model_version"] == "0.6.0"
    assert metadata["catalog_count"] == 147
    assert metadata["catalog_provenance"]["gps_geometry"] == "not_available"
    assert metadata["catalog_provenance"]["resort_domain_altitude_m"]["minimum"] == 1145
    assert metadata["catalog_provenance"]["resort_domain_altitude_m"]["maximum"] == 2265

    rows = client.get("/api/pistes?resort=formigal").json()
    assert len(rows) == 101
    assert all(row["cota_max_m"] is None and row["cota_min_m"] is None for row in rows)
    assert all(row["length_m"] is None and row["geometry_geojson"] is None for row in rows)
    assert all(row["elevation_status"] == "unverified_proxy" for row in rows)
    assert all(row["provenance_status"] == "unverified_proxy" for row in rows)


def test_api_sources_reports_unconnected_sources_explicitly():
    from fastapi.testclient import TestClient
    from app.main import app

    sources = TestClient(app).get("/api/sources").json()
    assert sources["open_meteo"]["status"] == "implemented"
    for source in ("aramon_opening", "aemet", "saih", "opening_history"):
        assert sources[source]["status"] == "not_connected"



def test_unknown_piste_length_uses_explicit_internal_1000m_proxy():
    result = simulate(PISTES[0], _weather(), 20)
    assert PISTES[0].length_m is None
    assert result["model_length_proxy_m"] == 1000.0
    assert result["model_length_proxy_status"] == "assumed_1000m_when_length_missing"



def test_fresh_sector_depth_observation_initializes_swe_with_density_prior():
    observation = {
        "resort": PISTES[0].resort,
        "sector": PISTES[0].sector,
        "depth_min_cm": 30,
        "depth_max_cm": 50,
        "observed_at": "2026-12-13T09:00:00+00:00",
        "source_id": "aramon_public_daily_snow_report",
        "source_record_id": "report-1:sector-1",
        "source_url": "https://www.aramon.com/formigal-panticosa/partes/parteNieve?prevision=0",
    }
    result = simulate(PISTES[0], _weather(), 100, initial_snow_observation=observation)
    assert result["initial_swe_status"] == "derived_from_fresh_aramon_sector_depth_range"
    assert result["initial_snow_observation"]["depth_min_cm"] == 30
    assert result["initial_snow_observation"]["depth_max_cm"] == 50
    assert result["initial_snow_depth_cm"]["p10"] >= 30
    assert result["initial_snow_depth_cm"]["p90"] <= 50
    assert result["initial_snow_observation"]["swe_conversion"].startswith("estimated_from_depth")


def test_snow_observation_cannot_be_applied_to_another_sector():
    observation = {
        "resort": "panticosa", "sector": "Petrosos",
        "depth_min_cm": 20, "depth_max_cm": 30,
    }
    with pytest.raises(ValueError, match="must match the piste"):
        simulate(PISTES[0], _weather(), 20, initial_snow_observation=observation)


def test_invalid_snow_depth_range_is_rejected():
    observation = {
        "resort": PISTES[0].resort, "sector": PISTES[0].sector,
        "depth_min_cm": 40, "depth_max_cm": 20,
    }
    with pytest.raises(ValueError, match="range is invalid"):
        simulate(PISTES[0], _weather(), 20, initial_snow_observation=observation)


def _first_step_weather(temp, precip=0.0, rain=0.0, snow=0.0, radiation=0.0):
    """Apply one controlled forcing step, then dry steps at the same temperature."""
    first = {"temperature_c": temp, "precip_mm": precip, "rain_mm": rain,
             "snowfall_cm": snow, "radiation_wm2": radiation}
    dry = {"temperature_c": temp, "precip_mm": 0.0, "rain_mm": 0.0,
           "snowfall_cm": 0.0, "radiation_wm2": 0.0}
    return [first] + [dry.copy() for _ in range(335)]


def test_memberwise_mass_balance_is_checked_at_every_hour():
    result = simulate(PISTES[0], _weather(temp=2, precip=7, rain=4, snow=5, radiation=120), 250, seed=33)
    for horizon in result["horizons"].values():
        assert horizon["mass_balance_max_abs_error_mm"] <= 1e-8


def test_solid_volume_density_identity_is_reported_and_finite():
    result = simulate(PISTES[0], _weather(temp=-3, precip=4, snow=4), 250, seed=34)
    for horizon in result["horizons"].values():
        assert set(horizon["snow_density_kg_l"]) == {"p10", "p50", "p90"}
        assert set(horizon["solid_snow_volume_cm"]) == {"p10", "p50", "p90"}
        assert all(value > 0 for value in horizon["snow_density_kg_l"].values())
        assert all(value >= 0 for value in horizon["solid_snow_volume_cm"].values())


def test_pure_rain_does_not_add_solid_swe_and_is_tracked_separately():
    piste = PISTES[0]
    dry = simulate(piste, _first_step_weather(10.0), 200, seed=41)
    rain = simulate(piste, _first_step_weather(10.0, precip=10.0, rain=10.0), 200, seed=41)
    dry_h = dry["horizons"]["24h"]
    rain_h = rain["horizons"]["24h"]
    assert rain_h["ice_swe_mm"] == dry_h["ice_swe_mm"]
    assert rain_h["ros_source_rain_on_snow_mm"]["p50"] > 0
    assert rain_h["ros_liquid_precipitation_on_snow_mm"]["p50"] >= rain_h["ros_source_rain_on_snow_mm"]["p50"]
    assert rain_h["ros_rain_on_snow_mm"] == rain_h["ros_liquid_precipitation_on_snow_mm"]


def test_pure_snow_adds_solid_mass_and_snow_volume():
    piste = PISTES[0]
    dry = simulate(piste, _first_step_weather(-8.0), 200, seed=42)
    snow = simulate(piste, _first_step_weather(-8.0, precip=10.0, snow=10.0), 200, seed=42)
    dry_h = dry["horizons"]["24h"]
    snow_h = snow["horizons"]["24h"]
    assert snow_h["ice_swe_mm"]["p50"] > dry_h["ice_swe_mm"]["p50"]
    assert snow_h["solid_snow_volume_cm"]["p50"] > dry_h["solid_snow_volume_cm"]["p50"]


def test_mixed_precipitation_separates_source_rain_from_liquid_phase():
    result = simulate(PISTES[0], _first_step_weather(3.0, precip=10.0, rain=4.0, snow=6.0), 250, seed=43)
    horizon = result["horizons"]["24h"]
    assert horizon["ros_source_rain_on_snow_mm"]["p50"] <= 4.0 + 1e-8
    assert horizon["ros_liquid_precipitation_on_snow_mm"]["p50"] >= horizon["ros_source_rain_on_snow_mm"]["p50"]
    assert horizon["ros_rain_on_snow_mm"] == horizon["ros_liquid_precipitation_on_snow_mm"]


def test_melt_is_not_counted_as_rain_on_snow():
    result = simulate(PISTES[0], _weather(temp=5.0, radiation=500.0), 200, seed=44)
    horizon = result["horizons"]["24h"]
    assert horizon["melt_mm"]["p50"] > 0
    assert horizon["ros_source_rain_on_snow_mm"]["p50"] == 0
    assert horizon["ros_liquid_precipitation_on_snow_mm"]["p50"] == 0


def test_refreezing_transfers_liquid_mass_to_solid_without_mass_creation():
    result = simulate(PISTES[0], _first_step_weather(-15.0, precip=10.0, rain=10.0), 200, seed=45)
    horizon = result["horizons"]["24h"]
    assert horizon["mass_balance_max_abs_error_mm"] <= 1e-8
    assert horizon["ice_swe_mm"]["p50"] > 0
    assert horizon["ros_source_rain_on_snow_mm"]["p50"] > 0


def test_heavy_rain_drains_only_excess_over_retention_capacity():
    result = simulate(PISTES[0], _first_step_weather(10.0, precip=50.0, rain=50.0), 200, seed=46)
    horizon = result["horizons"]["24h"]
    assert horizon["liquid_water_drainage_mm"]["p50"] > 0
    assert horizon["retained_liquid_water_mm"]["p50"] >= 0
    assert horizon["mass_balance_max_abs_error_mm"] <= 1e-8
