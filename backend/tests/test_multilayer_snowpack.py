import pytest

from app.multilayer_snowpack import (
    MultilayerSnowpackModel, SnowLayer, SnowpackState, SnowPhysicsParameters,
)


def test_snowfall_creates_distinct_layer_and_conserves_mass():
    model = MultilayerSnowpackModel()
    result = model.step({
        "air_temperature_c": -6.0,
        "snowfall_mm": 12.0,
        "rainfall_mm": 0.0,
        "shortwave_wm2": 0.0,
    })
    assert len(model.state.layers) == 1
    assert model.state.ice_swe_mm == pytest.approx(12.0)
    assert model.state.total_swe_mm == pytest.approx(12.0)
    assert abs(result.mass_balance_residual_mm) <= 1e-8


def test_energy_input_warms_cold_content_before_melting():
    state = SnowpackState(layers=[
        SnowLayer(ice_swe_mm=100.0, density_kg_m3=250.0,
                  temperature_c=-5.0, albedo=0.2)
    ])
    model = MultilayerSnowpackModel(state)
    result = model.step({
        "air_temperature_c": 1.0,
        "shortwave_wm2": 500.0,
        "sensible_heat_wm2": 0.0,
        "longwave_net_wm2": 0.0,
        "latent_heat_wm2": 0.0,
    })
    assert result.cold_content_after_mj_m2 <= result.cold_content_before_mj_m2
    assert result.melt_mm > 0.0
    assert result.mass_after_mm == pytest.approx(
        result.mass_before_mm - result.sublimation_mm - result.runoff_mm
    )


def test_negative_energy_cools_surface_without_creating_mass():
    state = SnowpackState(layers=[
        SnowLayer(ice_swe_mm=80.0, density_kg_m3=200.0,
                  temperature_c=-1.0)
    ])
    model = MultilayerSnowpackModel(state)
    result = model.step({
        "air_temperature_c": -15.0,
        "shortwave_wm2": 0.0,
        "longwave_net_wm2": -80.0,
        "sensible_heat_wm2": 0.0,
        "latent_heat_wm2": 0.0,
    })
    assert result.cold_content_after_mj_m2 > result.cold_content_before_mj_m2
    assert result.mass_after_mm == pytest.approx(80.0)
    assert result.mass_balance_residual_mm == pytest.approx(0.0, abs=1e-8)


def test_sublimation_energy_is_not_applied_twice_to_snow_temperature():
    state = SnowpackState(layers=[
        SnowLayer(ice_swe_mm=100.0, density_kg_m3=250.0,
                  temperature_c=-1.0, albedo=0.85)
    ])
    model = MultilayerSnowpackModel(state)
    result = model.step({
        "air_temperature_c": -1.0,
        "shortwave_wm2": 0.0,
        "longwave_net_wm2": 0.0,
        "sensible_heat_wm2": 0.0,
        "latent_heat_wm2": -100.0,
    })
    expected_sublimation = 100.0 * 3600.0 / 1_000_000.0 / 2.834
    assert result.sublimation_mm == pytest.approx(expected_sublimation)
    assert model.state.layers[-1].temperature_c == pytest.approx(-1.0)
    assert result.mass_after_mm == pytest.approx(
        100.0 - expected_sublimation - result.runoff_mm
    )
    assert result.mass_balance_residual_mm == pytest.approx(0.0, abs=1e-8)


def test_positive_latent_flux_is_rejected_before_state_mutation():
    state = SnowpackState(layers=[
        SnowLayer(ice_swe_mm=50.0, density_kg_m3=200.0, temperature_c=-3.0)
    ])
    model = MultilayerSnowpackModel(state)
    before = (
        model.state.total_swe_mm,
        model.state.cumulative_precipitation_mm,
        model.state.cumulative_runoff_mm,
    )
    with pytest.raises(ValueError, match="vapour-deposition mass source"):
        model.step({
            "air_temperature_c": -2.0,
            "snowfall_mm": 4.0,
            "rainfall_mm": 0.0,
            "shortwave_wm2": 0.0,
            "latent_heat_wm2": 5.0,
        })
    assert (
        model.state.total_swe_mm,
        model.state.cumulative_precipitation_mm,
        model.state.cumulative_runoff_mm,
    ) == before


def test_rain_on_bare_ground_is_not_added_to_snowpack():
    model = MultilayerSnowpackModel()
    result = model.step({
        "air_temperature_c": 5.0,
        "snowfall_mm": 0.0,
        "rainfall_mm": 7.0,
        "shortwave_wm2": 0.0,
    })
    assert model.state.total_swe_mm == 0.0
    assert result.runoff_mm == pytest.approx(7.0)
    assert model.state.cumulative_runoff_mm == pytest.approx(7.0)
    assert result.mass_balance_residual_mm == pytest.approx(0.0, abs=1e-8)


def test_multistep_mass_balance_including_melt_and_runoff():
    model = MultilayerSnowpackModel()
    forcings = [
        {"air_temperature_c": -5.0, "snowfall_mm": 40.0,
         "rainfall_mm": 0.0, "shortwave_wm2": 0.0},
        {"air_temperature_c": 2.0, "snowfall_mm": 0.0,
         "rainfall_mm": 12.0, "shortwave_wm2": 650.0,
         "sensible_heat_wm2": 50.0, "latent_heat_wm2": 0.0},
        {"air_temperature_c": -3.0, "snowfall_mm": 5.0,
         "rainfall_mm": 0.0, "shortwave_wm2": 0.0},
    ]
    diagnostics = model.run(forcings)
    assert all(abs(item.mass_balance_residual_mm) <= 1e-8
               for item in diagnostics)
    assert model.state.total_swe_mm == pytest.approx(
        sum(x.snowfall_mm + x.rainfall_mm - x.sublimation_mm - x.runoff_mm
            for x in diagnostics)
    )


def test_layer_count_is_bounded_without_changing_total_water_mass():
    model = MultilayerSnowpackModel(maximum_layers=3)
    for _ in range(8):
        model.step({
            "air_temperature_c": -8.0,
            "snowfall_mm": 2.0,
            "rainfall_mm": 0.0,
            "shortwave_wm2": 0.0,
        })
    assert len(model.state.layers) <= 3
    assert model.state.total_swe_mm == pytest.approx(16.0)


@pytest.mark.parametrize("forcing", [
    {"air_temperature_c": -2.0, "snowfall_mm": -1.0},
    {"air_temperature_c": float("nan"), "shortwave_wm2": 0.0},
    {"air_temperature_c": -2.0, "shortwave_wm2": -5.0},
])
def test_invalid_forcing_is_rejected(forcing):
    model = MultilayerSnowpackModel()
    with pytest.raises(ValueError):
        model.step(forcing)


def test_incomplete_precipitation_phase_partition_is_rejected():
    model = MultilayerSnowpackModel()
    with pytest.raises(ValueError, match="must equal precipitation_mm"):
        model.step({
            "air_temperature_c": -2.0,
            "precipitation_mm": 10.0,
            "snowfall_mm": 8.0,
            "rainfall_mm": 1.0,
            "shortwave_wm2": 0.0,
        })


def test_refreezing_consumes_cold_content_by_latent_heat():
    state = SnowpackState(layers=[
        SnowLayer(ice_swe_mm=100.0, liquid_swe_mm=10.0,
                  density_kg_m3=250.0, temperature_c=-5.0)
    ])
    model = MultilayerSnowpackModel(state, liquid_retention_fraction=0.2)
    cold_before = model.state.cold_content_mj_m2
    result = model.step({
        "air_temperature_c": -5.0,
        "shortwave_wm2": 0.0,
        "longwave_net_wm2": 0.0,
        "sensible_heat_wm2": 0.0,
        "latent_heat_wm2": 0.0,
    })
    latent_released = result.refreezing_mm * 0.334
    cold_after = model.state.cold_content_mj_m2
    assert result.refreezing_mm > 0.0
    assert cold_before - cold_after == pytest.approx(latent_released, abs=1e-8)
    assert result.mass_balance_residual_mm == pytest.approx(0.0, abs=1e-8)


def test_physics_parameters_are_versioned_and_exposed():
    params = SnowPhysicsParameters(version="test-prior-v1",
                                   fresh_snow_density_kg_m3=120.0,
                                   compaction_rate_per_hour=0.0)
    model = MultilayerSnowpackModel(parameters=params)
    model.step({
        "air_temperature_c": -8.0,
        "snowfall_mm": 4.0,
        "rainfall_mm": 0.0,
        "shortwave_wm2": 0.0,
    })
    assert model.parameters.version == "test-prior-v1"
    assert model.state.layers[-1].density_kg_m3 == pytest.approx(120.0)


def test_physics_parameter_ranges_are_enforced():
    with pytest.raises(ValueError, match="phase_transition_slope_per_c"):
        SnowPhysicsParameters(phase_transition_slope_per_c=0.0).validate()


def test_parameter_object_and_individual_overrides_are_mutually_exclusive():
    with pytest.raises(ValueError, match="either parameters"):
        MultilayerSnowpackModel(
            parameters=SnowPhysicsParameters(),
            fresh_snow_density_kg_m3=110.0,
        )


@pytest.mark.parametrize("initial_density", [700.0, 917.0])
def test_compaction_never_reduces_preexisting_dense_crust(initial_density):
    state = SnowpackState(layers=[
        SnowLayer(ice_swe_mm=100.0, density_kg_m3=initial_density,
                  temperature_c=-5.0)
    ])
    model = MultilayerSnowpackModel(state)
    result = model.step({
        "air_temperature_c": -5.0,
        "shortwave_wm2": 0.0,
        "longwave_net_wm2": 0.0,
        "sensible_heat_wm2": 0.0,
        "latent_heat_wm2": 0.0,
        "ground_heat_wm2": 0.0,
    })
    assert model.state.layers[0].density_kg_m3 >= initial_density
    assert model.state.layers[0].density_kg_m3 <= 917.0
    assert result.mass_balance_residual_mm == pytest.approx(0.0, abs=1e-8)


def test_warm_rain_advects_sensible_heat_into_snowpack_and_melts_ice():
    state = SnowpackState(layers=[
        SnowLayer(ice_swe_mm=20.0, density_kg_m3=250.0,
                  temperature_c=0.0, albedo=0.85)
    ])
    model = MultilayerSnowpackModel(state)
    result = model.step({
        "air_temperature_c": 2.0,
        "rain_temperature_c": 10.0,
        "snowfall_mm": 0.0,
        "rainfall_mm": 10.0,
        "shortwave_wm2": 0.0,
        "longwave_net_wm2": 0.0,
        "sensible_heat_wm2": 0.0,
        "latent_heat_wm2": 0.0,
    })
    expected_heat = 10.0 * 0.004186 * 10.0
    assert result.rain_advective_heat_mj_m2 == pytest.approx(expected_heat)
    assert result.melt_mm == pytest.approx(expected_heat / 0.334)
    assert result.mass_balance_residual_mm == pytest.approx(0.0, abs=1e-8)


def test_cold_rain_removes_sensible_heat_from_snowpack():
    state = SnowpackState(layers=[
        SnowLayer(ice_swe_mm=100.0, density_kg_m3=250.0,
                  temperature_c=0.0, albedo=0.85)
    ])
    model = MultilayerSnowpackModel(state)
    result = model.step({
        "air_temperature_c": -1.0,
        "rain_temperature_c": -5.0,
        "snowfall_mm": 0.0,
        "rainfall_mm": 10.0,
        "shortwave_wm2": 0.0,
        "longwave_net_wm2": 0.0,
        "sensible_heat_wm2": 0.0,
        "latent_heat_wm2": 0.0,
    })
    assert result.rain_advective_heat_mj_m2 == pytest.approx(-0.2093)
    assert result.refreezing_mm > 0.0
    assert model.state.layers[-1].temperature_c == pytest.approx(0.0, abs=1e-8)
    assert result.mass_balance_residual_mm == pytest.approx(0.0, abs=1e-8)


def test_rain_on_bare_ground_does_not_transfer_heat_to_snowpack():
    model = MultilayerSnowpackModel()
    result = model.step({
        "air_temperature_c": 5.0,
        "rain_temperature_c": 12.0,
        "snowfall_mm": 0.0,
        "rainfall_mm": 7.0,
        "shortwave_wm2": 0.0,
    })
    assert result.rain_advective_heat_mj_m2 == 0.0
    assert model.state.total_swe_mm == 0.0
    assert result.runoff_mm == pytest.approx(7.0)


def test_interlayer_conduction_redistributes_heat_without_changing_cold_content():
    state = SnowpackState(layers=[
        SnowLayer(ice_swe_mm=100.0, density_kg_m3=250.0,
                  temperature_c=-10.0, albedo=0.85),
        SnowLayer(ice_swe_mm=100.0, density_kg_m3=250.0,
                  temperature_c=-1.0, albedo=0.85),
    ])
    model = MultilayerSnowpackModel(state)
    cold_before = model.state.cold_content_mj_m2
    total_mass_before = model.state.total_swe_mm
    result = model.step({
        "air_temperature_c": -5.0,
        "shortwave_wm2": 0.0,
        "longwave_net_wm2": 0.0,
        "sensible_heat_wm2": 0.0,
        "latent_heat_wm2": 0.0,
        "ground_heat_wm2": 0.0,
    })
    lower, upper = model.state.layers
    assert lower.temperature_c > -10.0
    assert upper.temperature_c < -1.0
    assert model.state.cold_content_mj_m2 == pytest.approx(cold_before, abs=1e-8)
    assert model.state.total_swe_mm == pytest.approx(total_mass_before)
    assert result.net_energy_mj_m2 == pytest.approx(0.0)
    assert result.mass_balance_residual_mm == pytest.approx(0.0, abs=1e-8)


def test_thermal_conductivity_prior_is_range_checked():
    with pytest.raises(ValueError, match="snow_thermal_conductivity_w_m_k"):
        SnowPhysicsParameters(snow_thermal_conductivity_w_m_k=0.0).validate()
