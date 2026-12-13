"""NivoFusion-Pyrenees experimental ensemble snowpack screening model.

Water-equivalent mass is tracked explicitly as ice SWE plus retained liquid water.
This is a deliberately simple single-layer model, not an operational snowpack model.
"""
from collections.abc import Mapping, Sequence

import numpy as np

HORIZONS = {"24h": 24, "48h": 48, "72h": 72, "7d": 168, "14d": 336}
MODEL_VERSION = "0.6.0"
_REQUIRED_WEATHER_FIELDS = ("temperature_c", "precip_mm", "rain_mm", "snowfall_cm", "radiation_wm2")


def _finite(value, name):
    """Parse a finite scalar; malformed provider data must not silently become zero."""
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"weather field {name!r} must be a finite number") from exc
    if not np.isfinite(result):
        raise ValueError(f"weather field {name!r} must be a finite number")
    return result


def _sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30.0, 30.0)))


def _quantiles(values):
    """Return finite, ordered empirical ensemble quantiles."""
    values = np.asarray(values, dtype=float)
    if values.ndim != 1 or values.size == 0 or not np.all(np.isfinite(values)):
        raise ValueError("ensemble values must be a non-empty finite one-dimensional array")
    q10, q50, q90 = np.quantile(values, [0.10, 0.50, 0.90], method="linear")
    return {"p10": float(q10), "p50": float(q50), "p90": float(q90)}


def partition_precipitation(precip_mm, rain_mm, snowfall_cm, air_temp_c):
    """Partition total precipitation into solid/liquid SWE without creating mass.

    If total precipitation is unavailable/zero, snowfall is converted using the
    explicit 100 kg m-3 fresh-snow prior (1 cm snow ~= 1 mm SWE). Observed rain
    is treated as a lower bound on liquid precipitation, capped by total precip.
    """
    precip = max(0.0, _finite(precip_mm, "precip_mm"))
    rain = max(0.0, _finite(rain_mm, "rain_mm"))
    snow_swe = max(0.0, _finite(snowfall_cm, "snowfall_cm"))
    temperature = np.asarray(air_temp_c, dtype=float)
    if not np.all(np.isfinite(temperature)):
        raise ValueError("air_temp_c must contain only finite values")

    if precip == 0.0:
        solid = np.full_like(temperature, snow_swe, dtype=float)
        liquid = np.zeros_like(temperature, dtype=float)
    else:
        phase_temp = _sigmoid((1.0 - temperature) * 1.55)
        phase_snow = np.clip(snow_swe / precip, 0.0, 1.0)
        solid_fraction = np.clip(0.65 * phase_temp + 0.35 * phase_snow, 0.0, 1.0)
        observed_rain = min(rain, precip)
        solid = np.minimum(precip - observed_rain, precip * solid_fraction)
        liquid = precip - solid

    if np.any(solid < 0) or np.any(liquid < 0) or not np.allclose(solid + liquid, precip if precip > 0 else snow_swe):
        raise ArithmeticError("precipitation partition violated mass conservation")
    return solid, liquid


def _validate_weather(weather):
    if not isinstance(weather, Sequence) or isinstance(weather, (str, bytes)):
        raise ValueError("weather must be a sequence of hourly mappings")
    if len(weather) < max(HORIZONS.values()):
        raise ValueError("weather must contain 336 hourly steps for all five horizons")
    clean = []
    for index, row in enumerate(weather[:max(HORIZONS.values())]):
        if not isinstance(row, Mapping):
            raise ValueError(f"weather step {index} must be a mapping")
        missing = [field for field in _REQUIRED_WEATHER_FIELDS if field not in row]
        if missing:
            raise ValueError(f"weather step {index} missing required fields: {', '.join(missing)}")
        item = {field: _finite(row[field], field) for field in _REQUIRED_WEATHER_FIELDS}
        for field in ("precip_mm", "rain_mm", "snowfall_cm", "radiation_wm2"):
            if item[field] < 0:
                raise ValueError(f"weather step {index} field {field!r} cannot be negative")
        clean.append(item)
    return clean


def simulate(piste, weather, members=500, seed=17, initial_snow_observation=None):
    """Simulate hourly ensemble trajectories and return physical, not operational, metrics."""
    forcing_series = _validate_weather(weather)
    try:
        members = int(members)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("members must be an integer") from exc
    if members < 1:
        raise ValueError("members must be positive")
    members = min(members, 5000)
    try:
        seed = int(seed)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("seed must be an integer") from exc

    rng = np.random.default_rng(seed + sum(map(ord, piste.id)))
    altitude = (float(piste.upper_m) + float(piste.lower_m)) / 2.0
    if not np.isfinite(altitude):
        raise ValueError("piste elevation metadata must be finite")

    liquid_storage = np.zeros(members, dtype=float)
    initial_observation_metadata = None
    if initial_snow_observation is not None:
        if not isinstance(initial_snow_observation, Mapping):
            raise ValueError("initial_snow_observation must be a mapping")
        if initial_snow_observation.get("resort") != piste.resort or initial_snow_observation.get("sector") != piste.sector:
            raise ValueError("snow observation resort and sector must match the piste")
        depth_min = _finite(initial_snow_observation.get("depth_min_cm"), "depth_min_cm")
        depth_max = _finite(initial_snow_observation.get("depth_max_cm"), "depth_max_cm")
        if depth_min < 0 or depth_max < depth_min or depth_max <= 0 or depth_max > 1000:
            raise ValueError("snow observation depth range is invalid")
        # Aramon reports depth, not SWE. SWE is derived with an explicit density
        # prior; it is not an observed SWE measurement. A uniform draw within the
        # reported sector range is an uncertainty assumption, not a piste reading.
        density = np.clip(rng.normal(0.32, 0.035, members), 0.22, 0.45)
        initial_depth = rng.uniform(depth_min, depth_max, members)
        initial_ice_swe = initial_depth * density * 10.0
        initial_swe_status = "derived_from_fresh_aramon_sector_depth_range"
        initial_observation_metadata = {
            "source": initial_snow_observation.get("source_id", "aramon"),
            "source_record_id": initial_snow_observation.get("source_record_id"),
            "source_url": initial_snow_observation.get("source_url"),
            "observed_at": initial_snow_observation.get("observed_at"),
            "depth_min_cm": depth_min,
            "depth_max_cm": depth_max,
            "unit": "cm",
            "spatial_scope": "sector_report_not_individual_piste",
            "swe_conversion": "estimated_from_depth_using_simulated_density_prior_kg_l",
            "within_range_assignment": "uniform_ensemble_assumption_not_observed_piste_distribution",
        }
    else:
        initial_ice_swe = np.clip(
            rng.normal(180.0 + max(0.0, altitude - 1600.0) * 0.35, 65.0, members),
            5.0, 500.0
        )
        density = np.clip(rng.normal(0.32, 0.035, members), 0.22, 0.45)  # kg/L
        initial_depth = initial_ice_swe / (density * 10.0)
        initial_swe_status = "synthetic_unobserved_prior"
    ice_swe = initial_ice_swe.copy()
    ros_rain_cum = np.zeros(members)
    melt_cum = np.zeros(members)
    drained_cum = np.zeros(members)
    temp_bias = np.zeros(members)
    output = {}

    lower_penalty = max(0.0, (1750.0 - float(piste.lower_m)) / 350.0)
    model_length_proxy_m = float(piste.length_m) if piste.length_m is not None else 1000.0
    length_penalty = max(0.0, (model_length_proxy_m - 1800.0) / 1800.0)
    min_depth_cm = 12.0 + 5.0 * lower_penalty + 2.0 * length_penalty
    min_swe_mm = 25.0 + 8.0 * lower_penalty

    for hour, forcing in enumerate(forcing_series, start=1):
        lead_days = hour / 24.0
        temp_bias = 0.88 * temp_bias + rng.normal(
            0.0, 0.12 + 0.035 * np.sqrt(lead_days), members
        )
        air_temp = (forcing["temperature_c"] - 0.0065 * (altitude - 1900.0)
                    + temp_bias + rng.normal(0.0, 0.25 + 0.035 * np.sqrt(lead_days), members))

        solid_input, liquid_input = partition_precipitation(
            forcing["precip_mm"], forcing["rain_mm"],
            forcing["snowfall_cm"], air_temp
        )

        # Convert solid SWE to new-snow depth using a stated, temperature-dependent
        # parameterization. This density is simulated, not observed.
        fresh_density = np.clip(0.075 + 0.012 * np.maximum(air_temp, -12.0), 0.055, 0.20)
        old_depth_cm = ice_swe / (np.maximum(density, 0.12) * 10.0)
        new_depth_cm = solid_input / (fresh_density * 10.0)
        combined_depth = old_depth_cm + new_depth_cm
        density = np.clip(
            (density * old_depth_cm + fresh_density * new_depth_cm)
            / np.maximum(combined_depth, 1e-6), 0.12, 0.55
        )
        ice_swe += solid_input
        pack_ice_during_precipitation = ice_swe.copy()

        # Degree-day and shortwave melt proxy. Rain heat is deliberately omitted:
        # without rain temperature/energy observations it would add an unverified term.
        degree_day_melt = np.maximum(air_temp, 0.0) * (3.0 / 24.0)
        shortwave_melt = forcing["radiation_wm2"] * 0.00075
        melt = np.minimum(ice_swe, np.maximum(0.0, degree_day_melt + shortwave_melt))
        ice_swe -= melt
        melt_cum += melt

        # Explicit liquid reservoir: rain on snow and melt enter as liquid; refreezing
        # transfers mass to ice; excess above a small retention capacity drains.
        rain_on_snow = np.where(pack_ice_during_precipitation >= 5.0, liquid_input, 0.0)
        ros_rain_cum += rain_on_snow
        liquid_storage += rain_on_snow + melt
        refreeze_fraction = np.clip(np.maximum(-air_temp, 0.0) * 0.035, 0.0, 0.45)
        refrozen = np.minimum(liquid_storage, liquid_storage * refreeze_fraction)
        liquid_storage -= refrozen
        ice_swe += refrozen

        retention_capacity = 0.05 * ice_swe
        drained = np.maximum(0.0, liquid_storage - retention_capacity)
        liquid_storage -= drained
        drained_cum += drained

        # Compaction proxy; no wind redistribution or stratigraphy.
        density = np.clip(
            density + np.maximum(air_temp, -8.0) * 0.00012 + 0.000015,
            0.12, 0.58
        )

        if hour in HORIZONS.values():
            key = next(k for k, v in HORIZONS.items() if v == hour)
            depth_cm = ice_swe / (np.maximum(density, 0.12) * 10.0)
            total_swe = ice_swe + liquid_storage
            ros_threshold = np.maximum(5.0, 0.08 * initial_ice_swe)
            ros_severe_threshold = np.maximum(20.0, 0.25 * initial_ice_swe)
            ros_event = ros_rain_cum >= ros_threshold
            severe_ros = ros_rain_cum >= ros_severe_threshold
            physical_ok = (depth_cm >= min_depth_cm) & (total_swe >= min_swe_mm) & (~severe_ros)

            output[key] = {
                "swe_mm": _quantiles(total_swe),
                "ice_swe_mm": _quantiles(ice_swe),
                "retained_liquid_water_mm": _quantiles(liquid_storage),
                "snow_depth_cm": _quantiles(depth_cm),
                "physical_continuity_probability": float(np.mean(physical_ok)),
                "physical_continuity_criteria": {
                    "minimum_depth_cm": round(min_depth_cm, 1),
                    "minimum_swe_mm": round(min_swe_mm, 1),
                    "ros_event_threshold_mm": "max(5, 8% of initial modelled SWE)",
                    "ros_severe_threshold_mm": "max(20, 25% of initial modelled SWE)",
                    "ros_event_excluded": "severe threshold only"
                },
                "ros_risk_probability": float(np.mean(ros_event)),
                "ros_event_threshold_mm": _quantiles(ros_threshold),
                "ros_severe_threshold_mm": _quantiles(ros_severe_threshold),
                "ros_rain_on_snow_mm": _quantiles(ros_rain_cum),
                "ros_severe_member_count": int(np.count_nonzero(severe_ros)),
                "ros_severe_member_fraction": float(np.mean(severe_ros)),
                "liquid_water_drainage_mm": _quantiles(drained_cum),
                "melt_mm": _quantiles(melt_cum),
                "uncertainty": "very_high" if hour > 168 else "high",
                "confidence": "low_unvalidated",
                "uncertainty_drivers": (
                    ["sector_report_depth_range_not_piste_measurement", "density_prior_used_to_derive_swe"]
                    if initial_observation_metadata else ["synthetic_initial_swe", "no_current_sector_observation"]
                ) + ["no_local_calibration", "single_station_weather_grid", "single_layer_parameterization"],
                "ensemble_members": members
            }

    return {
        "piste_id": piste.id, "piste_name": piste.name, "resort": piste.resort,
        "sector": piste.sector, "difficulty": piste.difficulty,
        "geometry_status": "not_available",
        "elevation_status": "unverified_sector_proxy_not_piste_survey",
        "model_length_proxy_m": model_length_proxy_m,
        "model_length_proxy_status": "assumed_1000m_when_length_missing",
        "initial_swe_status": initial_swe_status,
        "initial_snow_depth_cm": _quantiles(initial_depth),
        "initial_snow_observation": initial_observation_metadata,
        "model_version": MODEL_VERSION,
        "horizons": output,
        "skiability": {"physical": "modelled_probability", "operational": "unknown"},
        "operational_open_probability": None,
        "operational_status": "unknown_no_official_feed",
        "limitations": [
            "single_layer_degree_day_model",
            "no_piste_gps_geometry",
            "no_local_probability_calibration",
        ] + (
            ["sector_report_not_piste_measurement", "swe_derived_using_density_prior"]
            if initial_observation_metadata
            else ["synthetic_initial_swe", "no_fresh_sector_depth_observation"]
        )
    }
