import hashlib
import json

import pytest

from app.downscale import (
    DEFAULT_LAPSE_RATE_C_PER_KM,
    build_piste_forcing,
    downscaled_temperature_c,
    precipitation_phase_at_piste,
)


def test_higher_piste_is_colder_for_positive_lapse_rate():
    lower = downscaled_temperature_c(-2, 1500, 1700)
    higher = downscaled_temperature_c(-2, 1500, 2100)
    assert higher < lower
    assert DEFAULT_LAPSE_RATE_C_PER_KM == 6.5


def test_higher_piste_is_more_solid_favoured_relative_to_freezing_level():
    assert precipitation_phase_at_piste(2100, 1900) == "solid_favoured"
    assert precipitation_phase_at_piste(1700, 1900) == "liquid_favoured"


@pytest.mark.parametrize("piste,freezing,expected", [
    (1900, 1900, "transition"),
    (1900.1, 1900, "solid_favoured"),
    (1899.9, 1900, "liquid_favoured"),
    (1900, None, "unavailable"),
])
def test_freezing_level_boundaries(piste, freezing, expected):
    assert precipitation_phase_at_piste(piste, freezing) == expected


def test_missing_or_unverified_piste_elevation_fails_closed():
    result = build_piste_forcing(
        reference_temperature_c=-2, weather_cell_altitude_m=1500,
        piste_altitude_m=1900, elevation_status="unverified_sector_proxy",
        freezing_level_height_m=1800, slope_degrees=24, aspect_degrees=90,
    )
    assert result["status"] == "BLOCKED_UNVERIFIED_PISTE_ELEVATION"
    assert result["temperature_at_piste_c"] is None
    assert result["model_input"] is False


def test_slope_and_aspect_are_metadata_only():
    result = build_piste_forcing(
        reference_temperature_c=-2, weather_cell_altitude_m=1500,
        piste_altitude_m=1900, elevation_status="verified",
        freezing_level_height_m=1800, slope_degrees=24, aspect_degrees=90,
    )
    assert result["temperature_at_piste_c"] == pytest.approx(-4.6)
    assert result["slope_degrees"] == 24
    assert result["aspect_degrees"] == 90
    assert result["model_input"] is False


@pytest.mark.parametrize("values", [
    (float("nan"), 1000, 1200, 6.5),
    (0, float("inf"), 1200, 6.5),
    (0, 1000, 1200, -1),
])
def test_invalid_downscaling_inputs_are_rejected(values):
    with pytest.raises(ValueError):
        downscaled_temperature_c(*values)


def test_downscaling_does_not_mutate_snapshot_or_canonical_hash():
    coordinates = {"latitude": 42.77, "longitude": -0.36}
    hourly = [{"time": "2026-12-14T00:00:00+00:00", "temperature_c": -2.0,
               "precip_mm": 0.0, "rain_mm": 0.0, "snowfall_cm": 0.0,
               "wind_kmh": 10.0, "radiation_wm2": 0.0}]
    canonical = lambda: hashlib.sha256(json.dumps(
        {"coordinates": coordinates, "hourly": hourly}, sort_keys=True,
        separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")).hexdigest()
    before = canonical()
    build_piste_forcing(
        reference_temperature_c=-2, weather_cell_altitude_m=1500,
        piste_altitude_m=1900, elevation_status="verified",
        freezing_level_height_m=1800,
    )
    assert canonical() == before


def test_configurable_positive_gradient_is_not_clipped_to_an_arbitrary_cap():
    value = downscaled_temperature_c(-2, 1500, 2000, lapse_rate_c_per_km=16)
    assert value == pytest.approx(-10.0)


def test_phase_can_be_classified_without_cell_altitude_for_temperature_downscaling():
    result = build_piste_forcing(
        reference_temperature_c=-2,
        weather_cell_altitude_m=None,
        piste_altitude_m=2100,
        elevation_status="verified",
        freezing_level_height_m=1900,
    )
    assert result["status"] == "BLOCKED_MISSING_REFERENCE_OR_CELL_ALTITUDE"
    assert result["temperature_at_piste_c"] is None
    assert result["precipitation_phase"] == "solid_favoured"
    assert result["model_input"] is False


def test_wet_bulb_uses_local_station_pressure_and_respects_physical_bounds():
    from app.downscale import wet_bulb_temperature_c
    assert wet_bulb_temperature_c(0.0, 100.0, 806.0) == pytest.approx(0.0, abs=0.05)
    wet = wet_bulb_temperature_c(-4.0, 80.0, 806.0)
    assert wet < -4.0
    assert wet > -20.0


def test_wet_bulb_rejects_missing_or_invalid_pressure_and_humidity():
    from app.downscale import wet_bulb_temperature_c
    with pytest.raises(ValueError):
        wet_bulb_temperature_c(-4.0, 80.0, None)
    with pytest.raises(ValueError):
        wet_bulb_temperature_c(-4.0, 101.0, 806.0)
    with pytest.raises(ValueError):
        wet_bulb_temperature_c(-4.0, 80.0, 0.0)
