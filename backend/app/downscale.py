"""Per-piste explanatory downscaling, deliberately isolated from the snow model.

The standard-atmosphere lapse rate is a configurable reference, not a local
mountain observation. No output from this module is fed into engine.simulate.
"""
from __future__ import annotations

DEFAULT_LAPSE_RATE_C_PER_KM = 6.5
LAPSE_RATE_REFERENCE = (
    "FAA AC 00-6B, Aviation Weather, Table 1-2, Standard Atmosphere: "
    "6.5 C per 1,000 m in the troposphere."
)
LAPSE_RATE_REFERENCE_URL = (
    "https://www.faa.gov/documentLibrary/media/Advisory_Circular/AC_00-6B.pdf"
)


def downscaled_temperature_c(
    reference_temperature_c: float,
    reference_altitude_m: float,
    piste_altitude_m: float,
    lapse_rate_c_per_km: float = DEFAULT_LAPSE_RATE_C_PER_KM,
) -> float:
    """Apply a configurable standard-atmosphere temperature gradient."""
    values = (reference_temperature_c, reference_altitude_m, piste_altitude_m,
              lapse_rate_c_per_km)
    if any(isinstance(value, bool) for value in values):
        raise ValueError("downscaling inputs must be numeric, not boolean")
    try:
        temperature, reference_altitude, piste_altitude, lapse_rate = map(float, values)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("downscaling inputs must be finite numbers") from exc
    import math
    if not all(math.isfinite(value) for value in
               (temperature, reference_altitude, piste_altitude, lapse_rate)):
        raise ValueError("downscaling inputs must be finite numbers")
    if lapse_rate < 0:
        raise ValueError("lapse_rate_c_per_km must be non-negative")
    return temperature - lapse_rate * (piste_altitude - reference_altitude) / 1000.0


def precipitation_phase_at_piste(
    piste_altitude_m: float,
    freezing_level_height_m: float | None,
) -> str:
    """Classify phase relative to the provider's 0 C level; equality is transition."""
    if freezing_level_height_m is None:
        return "unavailable"
    try:
        piste_altitude = float(piste_altitude_m)
        freezing_level = float(freezing_level_height_m)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("altitudes must be finite numbers") from exc
    import math
    if not math.isfinite(piste_altitude) or not math.isfinite(freezing_level):
        raise ValueError("altitudes must be finite numbers")
    if piste_altitude > freezing_level:
        return "solid_favoured"
    if piste_altitude < freezing_level:
        return "liquid_favoured"
    return "transition"


def _saturation_vapour_pressure_kpa(temperature_c: float) -> float:
    import math
    if temperature_c >= 0:
        return 0.61121 * math.exp(
            (18.678 - temperature_c / 234.5) * (temperature_c / (257.14 + temperature_c))
        )
    return 0.61115 * math.exp(
        (23.036 - temperature_c / 333.7) * (temperature_c / (279.82 + temperature_c))
    )


def wet_bulb_temperature_c(
    air_temperature_c: float,
    relative_humidity_pct: float,
    station_pressure_hpa: float,
) -> float:
    """Psychrometric wet-bulb estimate using measured local station pressure.

    Pressure is the station pressure at the observation elevation, not sea-level
    pressure. This is a screening estimate, not a machine-specific snowmaking model.
    """
    import math
    values = (air_temperature_c, relative_humidity_pct, station_pressure_hpa)
    if any(isinstance(value, bool) for value in values):
        raise ValueError("wet_bulb_inputs_must_be_finite_numbers")
    try:
        temperature, humidity, pressure_hpa = map(float, values)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("wet_bulb_inputs_must_be_finite_numbers") from exc
    if not all(math.isfinite(value) for value in (temperature, humidity, pressure_hpa)):
        raise ValueError("wet_bulb_inputs_must_be_finite_numbers")
    if not -80 <= temperature <= 60:
        raise ValueError("air_temperature_out_of_supported_range")
    if not 0 <= humidity <= 100:
        raise ValueError("relative_humidity_out_of_range")
    if pressure_hpa <= 0:
        raise ValueError("station_pressure_must_be_positive")
    if humidity == 0:
        return min(temperature, -80.0)
    actual_vapour_pressure = humidity / 100.0 * _saturation_vapour_pressure_kpa(temperature)
    pressure_kpa = pressure_hpa / 10.0

    def residual(wet_bulb: float) -> float:
        psychrometric_constant = 0.00066 * (1.0 + 0.00115 * wet_bulb) * pressure_kpa
        return (
            _saturation_vapour_pressure_kpa(wet_bulb)
            - psychrometric_constant * (temperature - wet_bulb)
            - actual_vapour_pressure
        )

    low, high = -100.0, temperature
    for _ in range(80):
        middle = (low + high) / 2.0
        if residual(middle) > 0:
            high = middle
        else:
            low = middle
    return (low + high) / 2.0


def build_piste_forcing(
    *,
    reference_temperature_c: float | None,
    weather_cell_altitude_m: float | None,
    piste_altitude_m: float | None,
    elevation_status: str,
    freezing_level_height_m: float | None = None,
    slope_degrees: float | None = None,
    aspect_degrees: float | None = None,
    lapse_rate_c_per_km: float = DEFAULT_LAPSE_RATE_C_PER_KM,
) -> dict:
    """Return an explanatory forcing record; fail closed on unverified elevations."""
    if elevation_status != "verified":
        return {
            "status": "BLOCKED_UNVERIFIED_PISTE_ELEVATION",
            "temperature_at_piste_c": None,
            "precipitation_phase": "unavailable",
            "slope_degrees": slope_degrees,
            "aspect_degrees": aspect_degrees,
            "model_input": False,
        }
    if piste_altitude_m is None:
        return {
            "status": "BLOCKED_MISSING_PISTE_ELEVATION",
            "temperature_at_piste_c": None,
            "precipitation_phase": "unavailable",
            "slope_degrees": slope_degrees,
            "aspect_degrees": aspect_degrees,
            "model_input": False,
        }
    phase = precipitation_phase_at_piste(piste_altitude_m, freezing_level_height_m)
    if reference_temperature_c is None or weather_cell_altitude_m is None:
        return {
            "status": "BLOCKED_MISSING_REFERENCE_OR_CELL_ALTITUDE",
            "temperature_at_piste_c": None,
            "precipitation_phase": phase,
            "slope_degrees": slope_degrees,
            "aspect_degrees": aspect_degrees,
            "model_input": False,
        }
    temperature = downscaled_temperature_c(
        reference_temperature_c, weather_cell_altitude_m, piste_altitude_m,
        lapse_rate_c_per_km,
    )
    return {
        "status": "EXPLANATORY_ONLY_NOT_ENGINE_FORCING",
        "temperature_at_piste_c": temperature,
        "precipitation_phase": phase,
        "slope_degrees": slope_degrees,
        "aspect_degrees": aspect_degrees,
        "lapse_rate_c_per_km": float(lapse_rate_c_per_km),
        "lapse_rate_reference": LAPSE_RATE_REFERENCE,
        "lapse_rate_reference_url": LAPSE_RATE_REFERENCE_URL,
        "model_input": False,
    }
