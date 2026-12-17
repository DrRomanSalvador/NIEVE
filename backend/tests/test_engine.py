from collections import Counter

import numpy as np
import pytest

from app.catalog import PISTES
from app.engine import (
    simulate, HORIZONS, MODEL_VERSION, partition_precipitation, _quantiles,
    _physical_continuity_metrics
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
    assert result["model_version"] == MODEL_VERSION == "0.6.1"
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
    assert metadata["model_version"] == "0.6.1"
    assert metadata["catalog_count"] == 101
    assert metadata["scope"] == ["formigal"]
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
    assert sources["open_meteo"]["status"] == "implemented_fail_closed"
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


# FASE 4 — stress and sensitivity coverage for P0/P1.
def _stress_series(first, count=1, total=336):
    """Repeat a controlled forcing block, then hold the same temperature dry."""
    first = {
        "temperature_c": first.get("temperature_c", -4.0),
        "precip_mm": first.get("precip_mm", 0.0),
        "rain_mm": first.get("rain_mm", 0.0),
        "snowfall_cm": first.get("snowfall_cm", 0.0),
        "radiation_wm2": first.get("radiation_wm2", 0.0),
    }
    dry = {
        "temperature_c": first["temperature_c"],
        "precip_mm": 0.0,
        "rain_mm": 0.0,
        "snowfall_cm": 0.0,
        "radiation_wm2": 0.0,
    }
    return [first.copy() for _ in range(count)] + [dry.copy() for _ in range(total - count)]


def _assert_quantiles_ordered(q):
    assert set(q) == {"p10", "p50", "p90"}
    assert 0.0 <= q["p10"] <= q["p50"] <= q["p90"]
    assert all(np.isfinite(value) for value in q.values())


def test_lower_density_clip_changes_volume_consistently_under_prolonged_cold():
    # At air temperatures <= -8 C the unchanged additive law contributes
    # -0.000945 kg/L per hour. This is a stress case, not a calibrated scenario.
    result = simulate(PISTES[0], _weather(temp=-15.0), 500, seed=601)
    horizon = result["horizons"]["14d"]
    density = horizon["snow_density_kg_l"]
    volume = horizon["solid_snow_volume_cm"]
    ice = horizon["ice_swe_mm"]

    _assert_quantiles_ordered(density)
    _assert_quantiles_ordered(volume)
    _assert_quantiles_ordered(ice)
    assert density["p50"] == pytest.approx(0.12, abs=1e-10)
    # With the lower density bound active, the same solid mass occupies
    # more volume than it would at the initial 0.32 kg/L reference density.
    assert volume["p50"] > ice["p50"] / (10.0 * 0.32)


def test_upper_density_clip_changes_volume_consistently_under_repeated_refreeze():
    # Repeated freezing rain adds liquid to an existing pack. The existing
    # 45% refreeze cap and 0.58 kg/L density ceiling are deliberately stressed.
    weather = _weather(temp=-15.0, precip=100.0, rain=100.0)
    result = simulate(PISTES[0], weather, 500, seed=602)
    horizon = result["horizons"]["24h"]
    density = horizon["snow_density_kg_l"]
    volume = horizon["solid_snow_volume_cm"]
    ice = horizon["ice_swe_mm"]

    _assert_quantiles_ordered(density)
    _assert_quantiles_ordered(volume)
    _assert_quantiles_ordered(ice)
    assert density["p50"] == pytest.approx(0.58, abs=1e-10)
    assert volume["p50"] == pytest.approx(
        ice["p50"] / (10.0 * 0.58), rel=1e-8, abs=1e-8
    )
    assert horizon["mass_balance_max_abs_error_mm"] <= 1e-8


def test_refreeze_after_complete_melt_reinitializes_positive_solid_volume():
    # A one-hour shortwave pulse melts the small observed pack completely;
    # sub-zero air then refreezes part of that melt in the same model step.
    observation = {
        "resort": PISTES[0].resort,
        "sector": PISTES[0].sector,
        "depth_min_cm": 1.0,
        "depth_max_cm": 1.1,
        "observed_at": "2026-12-13T00:00:00+00:00",
    }
    weather = _stress_series({
        "temperature_c": -15.0,
        "radiation_wm2": 100000.0,
    })
    result = simulate(
        PISTES[0], weather, 500, seed=603,
        initial_snow_observation=observation,
    )
    horizon = result["horizons"]["24h"]

    assert horizon["ice_swe_mm"]["p50"] > 0
    assert horizon["solid_snow_volume_cm"]["p50"] > 0
    assert 0 < horizon["snow_density_kg_l"]["p10"]
    assert horizon["mass_balance_max_abs_error_mm"] <= 1e-8
    _assert_quantiles_ordered(horizon["solid_snow_volume_cm"])
    _assert_quantiles_ordered(horizon["snow_density_kg_l"])


def test_refreeze_with_existing_pack_increases_density_without_mass_error():
    dry = simulate(PISTES[0], _weather(temp=-15.0), 500, seed=604)
    freezing_rain = simulate(
        PISTES[0],
        _stress_series({
            "temperature_c": -15.0,
            "precip_mm": 100.0,
            "rain_mm": 100.0,
        }),
        500,
        seed=604,
    )
    dry_h = dry["horizons"]["24h"]
    wet_h = freezing_rain["horizons"]["24h"]

    assert wet_h["ice_swe_mm"]["p50"] > dry_h["ice_swe_mm"]["p50"]
    assert wet_h["snow_density_kg_l"]["p50"] > dry_h["snow_density_kg_l"]["p50"]
    assert wet_h["solid_snow_volume_cm"]["p50"] > 0
    assert wet_h["mass_balance_max_abs_error_mm"] <= 1e-8


def test_compaction_law_separates_cold_and_positive_temperature_response():
    cold = simulate(PISTES[0], _weather(temp=-15.0), 500, seed=605)
    warm = simulate(PISTES[0], _weather(temp=5.0), 500, seed=605)
    cold_density = cold["horizons"]["24h"]["snow_density_kg_l"]["p50"]
    warm_density = warm["horizons"]["24h"]["snow_density_kg_l"]["p50"]

    # The current law changes sign at -0.125 C; no coefficients are modified.
    # Proportional melt alone preserves density, so the comparison isolates
    # the different signed compaction increments over the same seeded ensemble.
    assert warm_density > cold_density


@pytest.mark.parametrize(
    "forcing,source_upper,liquid_lower",
    [
        ({"temperature_c": 10.0, "precip_mm": 5.0, "rain_mm": 20.0}, 5.0, 5.0),
        ({"temperature_c": 10.0, "precip_mm": 10.0, "rain_mm": 0.0}, 0.0, 0.0),
    ],
)
def test_ros_source_and_liquid_quantiles_are_bounded_and_ordered(
    forcing, source_upper, liquid_lower
):
    result = simulate(
        PISTES[0], _stress_series(forcing), 500, seed=606
    )
    horizon = result["horizons"]["24h"]
    source = horizon["ros_source_rain_on_snow_mm"]
    liquid = horizon["ros_liquid_precipitation_on_snow_mm"]

    _assert_quantiles_ordered(source)
    _assert_quantiles_ordered(liquid)
    for quantile in ("p10", "p50", "p90"):
        assert 0.0 <= source[quantile] <= source_upper + 1e-8
        assert liquid[quantile] + 1e-8 >= source[quantile]
        assert liquid[quantile] >= liquid_lower - 1e-8
    assert horizon["ros_rain_on_snow_mm"] == liquid


def test_ros_liquid_quantiles_can_exceed_source_rain_when_phase_model_is_wetter():
    # With no provider rain, the legacy modelled-liquid ROS accumulator may
    # still be positive; it must not be relabelled as source rain.
    result = simulate(
        PISTES[0],
        _stress_series({
            "temperature_c": 10.0,
            "precip_mm": 10.0,
            "rain_mm": 0.0,
        }),
        500,
        seed=607,
    )
    horizon = result["horizons"]["24h"]
    source = horizon["ros_source_rain_on_snow_mm"]
    liquid = horizon["ros_liquid_precipitation_on_snow_mm"]

    assert all(source[q] == pytest.approx(0.0) for q in ("p10", "p50", "p90"))
    assert all(liquid[q] > source[q] for q in ("p10", "p50", "p90"))


# P2 — marginal and joint physical-continuity probabilities.
def _continuity_metrics(depth, swe, ros, depth_min=10.0, swe_min=20.0, ros_severe=30.0):
    return _physical_continuity_metrics(
        np.asarray(depth, dtype=float),
        np.asarray(swe, dtype=float),
        depth_min,
        swe_min,
        np.asarray(ros, dtype=float),
        np.asarray(ros_severe, dtype=float),
    )


def test_p2_all_probabilities_are_bounded_and_joint_is_below_each_marginal():
    metrics = _continuity_metrics(
        [11, 12, 9, 15], [21, 19, 25, 30], [10, 10, 35, 10]
    )
    marginal_keys = (
        "physical_depth_threshold_probability",
        "physical_swe_threshold_probability",
        "physical_ros_severe_exclusion_probability",
        "physical_continuity_probability",
    )
    for key in marginal_keys:
        assert 0.0 <= metrics[key] <= 1.0
    joint = metrics["physical_continuity_probability"]
    assert joint <= metrics["physical_depth_threshold_probability"]
    assert joint <= metrics["physical_swe_threshold_probability"]
    assert joint <= metrics["physical_ros_severe_exclusion_probability"]


def test_p2_empirical_frechet_bounds_hold_for_joint_probability():
    metrics = _continuity_metrics(
        [11, 11, 11, 9],
        [21, 21, 19, 21],
        [10, 35, 10, 10],
    )
    p_depth = metrics["physical_depth_threshold_probability"]
    p_swe = metrics["physical_swe_threshold_probability"]
    p_ros = metrics["physical_ros_severe_exclusion_probability"]
    p_joint = metrics["physical_continuity_probability"]
    assert p_joint <= min(p_depth, p_swe, p_ros)
    assert p_joint >= max(0.0, p_depth + p_swe + p_ros - 2.0)
    assert p_joint == pytest.approx(0.25)


def test_p2_one_hundred_percent_joint_when_every_member_passes():
    metrics = _continuity_metrics(
        [10, 11, 12, 13], [20, 21, 22, 23], [0, 5, 10, 15]
    )
    assert metrics["physical_continuity_probability"] == 1.0
    assert metrics["physical_continuity_counts"] == {
        "depth_pass": 4,
        "swe_pass": 4,
        "ros_severe_excluded": 4,
        "joint_pass": 4,
        "ensemble_members": 4,
    }


def test_p2_zero_joint_due_to_severe_ros_despite_depth_and_swe_pass():
    metrics = _continuity_metrics(
        [12, 13, 14, 15], [25, 26, 27, 28], [30, 31, 32, 33],
        depth_min=12, swe_min=25, ros_severe=30,
    )
    assert metrics["physical_depth_threshold_probability"] == 1.0
    assert metrics["physical_swe_threshold_probability"] == 1.0
    assert metrics["physical_ros_severe_exclusion_probability"] == 0.0
    assert metrics["physical_continuity_probability"] == 0.0
    assert metrics["physical_continuity_counts"]["joint_pass"] == 0


@pytest.mark.parametrize(
    "depth,swe",
    [
        ([9, 9, 9], [25, 25, 25]),
        ([12, 12, 12], [19, 19, 19]),
    ],
)
def test_p2_zero_joint_when_depth_or_swe_marginal_fails(depth, swe):
    metrics = _continuity_metrics(depth, swe, [0, 0, 0])
    assert metrics["physical_continuity_probability"] == 0.0
    assert metrics["physical_continuity_counts"]["joint_pass"] == 0


def test_p2_depth_and_swe_use_inclusive_thresholds_but_ros_exclusion_is_strict():
    metrics = _continuity_metrics(
        [10, 10, 10], [20, 20, 20], [29.999, 30.0, 30.001],
        depth_min=10, swe_min=20, ros_severe=30,
    )
    assert metrics["physical_depth_threshold_probability"] == 1.0
    assert metrics["physical_swe_threshold_probability"] == 1.0
    assert metrics["physical_ros_severe_exclusion_probability"] == pytest.approx(1 / 3)
    assert metrics["physical_continuity_counts"]["joint_pass"] == 1


def test_p2_probabilities_and_counts_are_published_at_all_five_horizons():
    result = simulate(PISTES[0], _weather(), members=500, seed=701)
    assert set(result["horizons"]) == {"24h", "48h", "72h", "7d", "14d"}
    for horizon in result["horizons"].values():
        counts = horizon["physical_continuity_counts"]
        n = counts["ensemble_members"] == 500
        assert n
        assert counts["joint_pass"] <= counts["depth_pass"]
        assert counts["joint_pass"] <= counts["swe_pass"]
        assert counts["joint_pass"] <= counts["ros_severe_excluded"]
        assert horizon["physical_continuity_probability"] == pytest.approx(
            counts["joint_pass"] / counts["ensemble_members"]
        )
        assert horizon["physical_depth_threshold_probability"] == pytest.approx(
            counts["depth_pass"] / counts["ensemble_members"]
        )
        assert horizon["physical_swe_threshold_probability"] == pytest.approx(
            counts["swe_pass"] / counts["ensemble_members"]
        )
        assert horizon["physical_ros_severe_exclusion_probability"] == pytest.approx(
            counts["ros_severe_excluded"] / counts["ensemble_members"]
        )
        for key in (
            "physical_depth_threshold_probability",
            "physical_swe_threshold_probability",
            "physical_ros_severe_exclusion_probability",
            "physical_continuity_probability",
        ):
            assert 0.0 <= horizon[key] <= 1.0


def test_p2_joint_probability_uses_memberwise_masks_not_marginal_quantiles():
    # Identical marginal samples (and therefore identical marginal quantiles)
    # can have different dependence structures and different joint frequencies.
    depth = [11, 11, 9, 9]
    swe = [21, 21, 19, 19]
    ros_correlated = [0, 0, 40, 40]
    ros_anticorrelated = [40, 40, 0, 0]
    correlated = _continuity_metrics(depth, swe, ros_correlated)
    anticorrelated = _continuity_metrics(depth, swe, ros_anticorrelated)

    assert np.quantile(ros_correlated, [0.1, 0.5, 0.9]).tolist() == np.quantile(
        ros_anticorrelated, [0.1, 0.5, 0.9]
    ).tolist()
    assert correlated["physical_depth_threshold_probability"] == anticorrelated["physical_depth_threshold_probability"]
    assert correlated["physical_swe_threshold_probability"] == anticorrelated["physical_swe_threshold_probability"]
    assert correlated["physical_ros_severe_exclusion_probability"] == anticorrelated["physical_ros_severe_exclusion_probability"]
    assert correlated["physical_continuity_probability"] == 0.5
    assert anticorrelated["physical_continuity_probability"] == 0.0


def test_p2_metrics_are_reproducible_with_fixed_seed():
    first = simulate(PISTES[0], _weather(temp=2, precip=4, rain=2), members=500, seed=702)
    second = simulate(PISTES[0], _weather(temp=2, precip=4, rain=2), members=500, seed=702)
    for horizon in HORIZONS:
        for key in (
            "physical_depth_threshold_probability",
            "physical_swe_threshold_probability",
            "physical_ros_severe_exclusion_probability",
            "physical_continuity_probability",
            "physical_continuity_counts",
        ):
            assert first["horizons"][horizon][key] == second["horizons"][horizon][key]



def test_railway_production_abstains_without_fresh_real_snow_observation(monkeypatch):
    monkeypatch.setenv("RAILWAY_ENVIRONMENT_NAME", "production")

    result = simulate(PISTES[0], _weather(), members=40)

    assert result["status"] == "NOT_EVALUABLE"
    assert result["estimate_status"] == "MISSING"
    assert result["abstention_reason"] == "fresh_sector_snow_observation_missing"
    assert result["initial_swe_status"] == "missing_fresh_sector_observation"
    assert result["initial_snow_depth_cm"] is None
    assert result["initial_snow_observation"] is None
    assert set(result["horizons"]) == set(HORIZONS)
    assert all(
        horizon["status"] == "NOT_EVALUABLE"
        and horizon["estimate_status"] == "MISSING"
        and horizon["abstention_reason"] == "fresh_sector_snow_observation_missing"
        for horizon in result["horizons"].values()
    )
    assert all(
        horizon["swe_mm"] == {"p10": None, "p50": None, "p90": None}
        and horizon["snow_depth_cm"] == {"p10": None, "p50": None, "p90": None}
        and horizon["physical_continuity_probability"] is None
        and horizon["ros_risk_probability"] is None
        for horizon in result["horizons"].values()
    )


def test_railway_production_keeps_modelled_output_when_fresh_sector_observation_exists(monkeypatch):
    monkeypatch.setenv("RAILWAY_ENVIRONMENT_NAME", "production")
    observation = {
        "resort": PISTES[0].resort,
        "sector": PISTES[0].sector,
        "depth_min_cm": 30.0,
        "depth_max_cm": 50.0,
        "source_id": "test_official_sector_report",
        "source_url": "https://example.invalid/report",
        "observed_at": "2026-12-17T10:00:00+01:00",
    }

    result = simulate(
        PISTES[0], _weather(), members=40,
        initial_snow_observation=observation,
    )

    assert result["initial_swe_status"] == "derived_from_fresh_aramon_sector_depth_range"
    assert result["initial_snow_observation"]["spatial_scope"] == "sector_report_not_individual_piste"
    assert result["horizons"]["24h"]["snow_depth_cm"]["p50"] is not None
