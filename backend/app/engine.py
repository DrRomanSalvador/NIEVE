"""NivoFusion-Pyrenees experimental ensemble snowpack screening model.

Water-equivalent mass is tracked explicitly as ice SWE plus retained liquid water.
Solid snow volume is an explicit ensemble state; density is derived from solid
SWE and that volume. This remains a deliberately simple, uncalibrated model.
"""
from collections.abc import Mapping, Sequence

import numpy as np

HORIZONS = {"24h": 24, "48h": 48, "72h": 72, "7d": 168, "14d": 336}
MODEL_VERSION = "0.6.2"
_REQUIRED_WEATHER_FIELDS = ("temperature_c", "precip_mm", "rain_mm", "snowfall_cm", "radiation_wm2")
_MASS_BALANCE_ATOL_MM = 1e-8
_VOLUME_ATOL_CM = 1e-10


def _finite(value, name):
    """Parse a finite scalar; malformed provider data must not silently become zero."""
    if isinstance(value, bool):
        raise ValueError(f"weather field {name!r} must be numeric, not boolean")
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


def _derive_density(ice_swe, solid_volume_cm, fallback_density):
    """Derive bulk density (kg/L) from solid SWE (mm) and snow depth (cm)."""
    density = np.asarray(fallback_density, dtype=float).copy()
    occupied = solid_volume_cm > _VOLUME_ATOL_CM
    density[occupied] = ice_swe[occupied] / (10.0 * solid_volume_cm[occupied])
    if np.any(~np.isfinite(density)) or np.any(density <= 0):
        raise ArithmeticError("derived snow density must remain finite and positive")
    return density


def _assert_mass_balance(expected_total, actual_total):
    """Fail loudly if any Monte Carlo member gains or loses unaccounted water mass."""
    residual = np.asarray(actual_total, dtype=float) - np.asarray(expected_total, dtype=float)
    if not np.all(np.isfinite(residual)) or np.any(np.abs(residual) > _MASS_BALANCE_ATOL_MM):
        raise ArithmeticError(
            "hourly snowpack mass balance failed; "
            f"maximum absolute residual={float(np.max(np.abs(residual))):.12g} mm"
        )
    return float(np.max(np.abs(residual))) if residual.size else 0.0

def _assert_solid_state(ice_swe, solid_volume_cm, density):
    """Check member-wise identity SWE = 10 * density * snow depth."""
    if (np.any(ice_swe < 0) or np.any(solid_volume_cm < 0)
            or np.any(density <= 0) or not np.all(np.isfinite(density))):
        raise ArithmeticError("solid snow state must be finite and non-negative")
    occupied = solid_volume_cm > _VOLUME_ATOL_CM
    if np.any((~occupied) & (ice_swe > _MASS_BALANCE_ATOL_MM)):
        raise ArithmeticError("positive solid SWE cannot have zero solid volume")
    residual = ice_swe[occupied] - 10.0 * density[occupied] * solid_volume_cm[occupied]
    if not np.all(np.isfinite(residual)) or np.any(np.abs(residual) > _MASS_BALANCE_ATOL_MM):
        raise ArithmeticError("member-wise SWE/volume/density identity failed")


def _physical_continuity_metrics(
    depth_cm, total_swe, min_depth_cm, min_swe_mm,
    ros_liquid_precip_cum, ros_severe_threshold
):
    """Return empirical marginal and joint physical-continuity probabilities.

    All masks are evaluated member-wise over the same ensemble. ROS exclusion
    is strict (< threshold), so equality belongs to the severe-ROS event.
    """
    depth = np.asarray(depth_cm, dtype=float)
    swe = np.asarray(total_swe, dtype=float)
    ros_liquid = np.asarray(ros_liquid_precip_cum, dtype=float)
    if (depth.ndim != 1 or depth.size == 0 or swe.shape != depth.shape
            or ros_liquid.shape != depth.shape):
        raise ValueError("physical continuity inputs must be same-sized non-empty 1D arrays")
    if not (np.all(np.isfinite(depth)) and np.all(np.isfinite(swe))
            and np.all(np.isfinite(ros_liquid))):
        raise ValueError("physical continuity inputs must be finite")

    try:
        depth_threshold = np.broadcast_to(np.asarray(min_depth_cm, dtype=float), depth.shape)
        swe_threshold = np.broadcast_to(np.asarray(min_swe_mm, dtype=float), depth.shape)
        severe_threshold = np.broadcast_to(
            np.asarray(ros_severe_threshold, dtype=float), depth.shape
        )
    except ValueError as exc:
        raise ValueError("physical continuity thresholds must be scalar or member-aligned") from exc
    if not (np.all(np.isfinite(depth_threshold)) and np.all(np.isfinite(swe_threshold))
            and np.all(np.isfinite(severe_threshold))):
        raise ValueError("physical continuity thresholds must be finite")

    depth_pass = depth >= depth_threshold
    swe_pass = swe >= swe_threshold
    ros_severe_excluded = ros_liquid < severe_threshold
    physical_ok = depth_pass & swe_pass & ros_severe_excluded
    members = int(depth.size)

    return {
        "physical_depth_threshold_probability": float(np.mean(depth_pass)),
        "physical_swe_threshold_probability": float(np.mean(swe_pass)),
        "physical_ros_severe_exclusion_probability": float(np.mean(ros_severe_excluded)),
        "physical_continuity_probability": float(np.mean(physical_ok)),
        "physical_continuity_counts": {
            "depth_pass": int(np.count_nonzero(depth_pass)),
            "swe_pass": int(np.count_nonzero(swe_pass)),
            "ros_severe_excluded": int(np.count_nonzero(ros_severe_excluded)),
            "joint_pass": int(np.count_nonzero(physical_ok)),
            "ensemble_members": members,
        },
    }


def simulate(piste, weather, members=500, seed=17, initial_snow_observation=None):
    """Simulate hourly ensemble trajectories and return physical, not operational, metrics.

    Volume closure assumptions:
    - New solid SWE adds volume at the existing fresh-snow density parameterization.
    - Melt removes solid volume at the bulk density immediately before melt.
    - Refrozen liquid is assumed to occupy existing pore space; it adds solid SWE
      but no external snowpack volume. Pore geometry is not observed or calibrated.
    - The existing additive density-compaction proxy is retained. Volume is then
      derived from mass and the resulting density, so compaction cannot change mass.

    These are explicit single-layer closure assumptions, not calibrated snow physics.
    """
    forcing_series = _validate_weather(weather)
    if isinstance(members, bool) or isinstance(seed, bool):
        raise ValueError("members and seed must be integers, not booleans")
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

    elevation_verified = getattr(piste, "elevation_status", None) == "verified"
    altitude = None
    if elevation_verified:
        try:
            upper_m, lower_m = float(piste.upper_m), float(piste.lower_m)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("verified piste elevations must be finite numbers") from exc
        if not np.isfinite(upper_m) or not np.isfinite(lower_m) or upper_m < lower_m:
            raise ValueError("verified piste elevation metadata is invalid")
        altitude = (upper_m + lower_m) / 2.0

    length_verified = getattr(piste, "length_status", None) == "verified"
    model_length_proxy_m = None
    if length_verified:
        if getattr(piste, "length_m", None) is None:
            raise ValueError("verified piste length is missing")
        model_length_proxy_m = _finite(piste.length_m, "piste.length_m")
        if model_length_proxy_m <= 0:
            raise ValueError("verified piste length must be positive")

    # Common random numbers prevent arbitrary per-piste differences when all
    # available numerical inputs are shared at resort-cell scale.
    has_piste_specific_inputs = elevation_verified or length_verified or initial_snow_observation is not None
    rng_seed = seed + sum(map(ord, piste.id)) if has_piste_specific_inputs else seed
    rng = np.random.default_rng(rng_seed)

    liquid_storage = np.zeros(members, dtype=float)
    initial_observation_metadata = None
    if initial_snow_observation is not None:
        if not isinstance(initial_snow_observation, Mapping):
            raise ValueError("initial_snow_observation must be a mapping")
        if initial_snow_observation.get("resort") != piste.resort or initial_snow_observation.get("sector") != piste.sector:
            raise ValueError("snow observation resort and sector must match the piste")
        if (
            initial_snow_observation.get("spatial_scope") != "individual_piste"
            or initial_snow_observation.get("piste_id") != piste.id
        ):
            raise ValueError(
                "initial snow observation must identify this exact piste; sector reports are context only"
            )
        depth_min = _finite(initial_snow_observation.get("depth_min_cm"), "depth_min_cm")
        depth_max = _finite(initial_snow_observation.get("depth_max_cm"), "depth_max_cm")
        if depth_min < 0 or depth_max < depth_min or depth_max <= 0 or depth_max > 1000:
            raise ValueError("snow observation depth range is invalid")
        # A piste-specific depth range is not SWE. SWE is derived with an explicit
        # density prior; it is not an observed SWE measurement. A uniform draw
        # within the range is an uncertainty assumption, not an observed distribution.
        density = np.clip(rng.normal(0.32, 0.035, members), 0.22, 0.45)
        initial_depth = rng.uniform(depth_min, depth_max, members)
        initial_ice_swe = initial_depth * density * 10.0
        initial_swe_status = "derived_from_piste_specific_depth_range"
        initial_observation_metadata = {
            "source": initial_snow_observation.get("source_id", "aramon"),
            "source_record_id": initial_snow_observation.get("source_record_id"),
            "source_url": initial_snow_observation.get("source_url"),
            "observed_at": initial_snow_observation.get("observed_at"),
            "depth_min_cm": depth_min,
            "depth_max_cm": depth_max,
            "unit": "cm",
            "spatial_scope": "individual_piste",
            "piste_id": piste.id,
            "swe_conversion": "estimated_from_depth_using_simulated_density_prior_kg_l",
            "within_range_assignment": "uniform_ensemble_assumption_not_observed_piste_distribution",
        }
    else:
        initial_prior_mean_mm = (
            180.0 + max(0.0, altitude - 1600.0) * 0.35
            if altitude is not None else 180.0
        )
        initial_ice_swe = np.clip(
            rng.normal(initial_prior_mean_mm, 65.0, members),
            5.0, 500.0
        )
        density = np.clip(rng.normal(0.32, 0.035, members), 0.22, 0.45)  # kg/L
        initial_depth = initial_ice_swe / (density * 10.0)
        initial_swe_status = "synthetic_unobserved_prior"

    ice_swe = initial_ice_swe.copy()
    # The initial observation-derived depth and density are the initial volume state.
    solid_volume_cm = initial_depth.copy()
    ros_liquid_precip_cum = np.zeros(members)
    ros_source_rain_cum = np.zeros(members)
    melt_cum = np.zeros(members)
    drained_cum = np.zeros(members)
    temp_bias = np.zeros(members)
    max_mass_balance_error_mm = 0.0
    output = {}

    lower_penalty = (
        max(0.0, (1750.0 - float(piste.lower_m)) / 350.0)
        if elevation_verified else 0.0
    )
    length_penalty = (
        max(0.0, (model_length_proxy_m - 1800.0) / 1800.0)
        if model_length_proxy_m is not None else 0.0
    )
    min_depth_cm = 12.0 + 5.0 * lower_penalty + 2.0 * length_penalty
    min_swe_mm = 25.0 + 8.0 * lower_penalty

    for hour, forcing in enumerate(forcing_series, start=1):
        lead_days = hour / 24.0
        temp_bias = 0.88 * temp_bias + rng.normal(
            0.0, 0.12 + 0.035 * np.sqrt(lead_days), members
        )
        lapse_rate_adjustment = (
            0.0065 * (altitude - 1900.0) if altitude is not None else 0.0
        )
        air_temp = (
            forcing["temperature_c"] - lapse_rate_adjustment
            + temp_bias + rng.normal(0.0, 0.25 + 0.035 * np.sqrt(lead_days), members)
        )

        mass_before_step = ice_swe + liquid_storage
        solid_input, liquid_input = partition_precipitation(
            forcing["precip_mm"], forcing["rain_mm"],
            forcing["snowfall_cm"], air_temp
        )

        # Add new snow as mass and bulk volume at the existing fresh-snow density.
        fresh_density = np.clip(0.075 + 0.012 * np.maximum(air_temp, -12.0), 0.055, 0.20)
        fresh_volume_cm = solid_input / (fresh_density * 10.0)
        solid_volume_cm += fresh_volume_cm
        ice_swe += solid_input
        density = _derive_density(ice_swe, solid_volume_cm, density)
        pack_ice_during_precipitation = ice_swe.copy()

        # Existing degree-day and shortwave melt proxy; no new energy coefficients.
        degree_day_melt = np.maximum(air_temp, 0.0) * (3.0 / 24.0)
        shortwave_melt = forcing["radiation_wm2"] * 0.00075
        melt = np.minimum(ice_swe, np.maximum(0.0, degree_day_melt + shortwave_melt))

        # Remove mass and its proportional bulk volume at pre-melt density.
        pre_melt_density = density.copy()
        melt_volume_cm = np.divide(
            melt, 10.0 * pre_melt_density,
            out=np.zeros_like(melt), where=pre_melt_density > 0
        )
        ice_swe -= melt
        solid_volume_cm -= melt_volume_cm
        solid_volume_cm = np.maximum(solid_volume_cm, 0.0)
        ice_swe = np.maximum(ice_swe, 0.0)
        melt_cum += melt
        density = _derive_density(ice_swe, solid_volume_cm, pre_melt_density)

        # ROS keeps its historical liquid-phase definition; source rain is separate.
        on_snow = pack_ice_during_precipitation >= 5.0
        source_rain = min(forcing["rain_mm"], forcing["precip_mm"])
        source_rain_on_snow = np.where(on_snow, source_rain, 0.0)
        liquid_precip_on_snow = np.where(on_snow, liquid_input, 0.0)
        ros_source_rain_cum += source_rain_on_snow
        ros_liquid_precip_cum += liquid_precip_on_snow

        # Liquid reservoir: rain and melt enter; refreezing transfers mass to ice.
        liquid_storage += liquid_precip_on_snow + melt
        refreeze_fraction = np.clip(np.maximum(-air_temp, 0.0) * 0.035, 0.0, 0.45)
        refrozen = np.minimum(liquid_storage, liquid_storage * refreeze_fraction)
        liquid_storage -= refrozen
        # If no solid skeleton remains, there is no pore space to fill: initialize
        # volume for the newly refrozen mass at the last effective bulk density.
        empty_solid_pack = solid_volume_cm <= _VOLUME_ATOL_CM
        refrozen_volume_cm = np.zeros(members, dtype=float)
        refrozen_volume_cm[empty_solid_pack] = (
            refrozen[empty_solid_pack] / (10.0 * density[empty_solid_pack])
        )
        solid_volume_cm += refrozen_volume_cm
        ice_swe += refrozen
        # Otherwise refrozen water fills existing pore space (no added external
        # snowpack volume); bulk density therefore rises at fixed volume.
        density = _derive_density(ice_swe, solid_volume_cm, density)

        retention_capacity = 0.05 * ice_swe
        drained = np.maximum(0.0, liquid_storage - retention_capacity)
        liquid_storage -= drained
        drained_cum += drained

        # Existing additive compaction proxy. Re-derive volume to preserve mass.
        compaction_increment = np.maximum(air_temp, -8.0) * 0.00012 + 0.000015
        compacted_density = np.clip(density + compaction_increment, 0.12, 0.58)
        occupied = solid_volume_cm > _VOLUME_ATOL_CM
        solid_volume_cm[occupied] = ice_swe[occupied] / (10.0 * compacted_density[occupied])
        density = np.where(occupied, compacted_density, density)
        _assert_solid_state(ice_swe, solid_volume_cm, density)

        if (np.any(liquid_storage < 0) or not np.all(np.isfinite(liquid_storage))):
            raise ArithmeticError("liquid water state became negative or non-finite")

        expected_total = mass_before_step + solid_input + liquid_precip_on_snow - drained
        actual_total = ice_swe + liquid_storage
        max_mass_balance_error_mm = max(
            max_mass_balance_error_mm,
            _assert_mass_balance(expected_total, actual_total)
        )

        if hour in HORIZONS.values():
            key = next(k for k, v in HORIZONS.items() if v == hour)
            depth_cm = solid_volume_cm
            total_swe = ice_swe + liquid_storage
            ros_threshold = np.maximum(5.0, 0.08 * initial_ice_swe)
            ros_severe_threshold = np.maximum(20.0, 0.25 * initial_ice_swe)
            ros_event = ros_liquid_precip_cum >= ros_threshold
            severe_ros = ros_liquid_precip_cum >= ros_severe_threshold
            continuity_metrics = _physical_continuity_metrics(
                depth_cm, total_swe, min_depth_cm, min_swe_mm,
                ros_liquid_precip_cum, ros_severe_threshold
            )

            ros_liquid_quantiles = _quantiles(ros_liquid_precip_cum)
            output[key] = {
                "swe_mm": _quantiles(total_swe),
                "ice_swe_mm": _quantiles(ice_swe),
                "retained_liquid_water_mm": _quantiles(liquid_storage),
                "snow_depth_cm": _quantiles(depth_cm),
                "snow_density_kg_l": _quantiles(density),
                "solid_snow_volume_cm": _quantiles(solid_volume_cm),
                **continuity_metrics,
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
                # Backward-compatible alias: historical field is modelled liquid phase,
                # not provider rain alone.
                "ros_rain_on_snow_mm": ros_liquid_quantiles,
                "ros_liquid_precipitation_on_snow_mm": ros_liquid_quantiles,
                "ros_source_rain_on_snow_mm": _quantiles(ros_source_rain_cum),
                "ros_severe_member_count": int(np.count_nonzero(severe_ros)),
                "ros_severe_member_fraction": float(np.mean(severe_ros)),
                "liquid_water_drainage_mm": _quantiles(drained_cum),
                "melt_mm": _quantiles(melt_cum),
                "mass_balance_max_abs_error_mm": max_mass_balance_error_mm,
                "uncertainty": "very_high" if hour > 168 else "high",
                "confidence": "low_unvalidated",
                "uncertainty_drivers": (
                    ["piste_depth_range_not_swe_measurement", "density_prior_used_to_derive_swe"]
                    if initial_observation_metadata else ["synthetic_initial_swe", "no_current_piste_specific_snow_observation"]
                ) + [
                    "no_local_calibration", "single_station_weather_grid",
                    "single_layer_parameterization",
                ] + (
                    ["unverified_piste_elevation_not_used_for_downscaling"]
                    if altitude is None else []
                ) + (
                    ["unverified_piste_length_not_used"]
                    if model_length_proxy_m is None else []
                ) + ["resort_weather_cell_shared_across_pistes"],
                "ensemble_members": members
            }

    return {
        "piste_id": piste.id, "piste_name": piste.name, "resort": piste.resort,
        "sector": piste.sector, "difficulty": piste.difficulty,
        "geometry_status": getattr(piste, "geometry_status", "not_available"),
        "elevation_status": getattr(piste, "elevation_status", "unverified_sector_proxy"),
        "model_length_proxy_m": model_length_proxy_m,
        "model_length_proxy_status": "verified" if model_length_proxy_m is not None else "not_available_unverified_not_used",
        "initial_swe_status": initial_swe_status,
        "initial_snow_depth_cm": _quantiles(initial_depth),
        "initial_snow_observation": initial_observation_metadata,
        "model_version": MODEL_VERSION,
        "spatial_scope": (
            "piste_specific_initial_observation_with_resort_weather_forcing"
            if initial_observation_metadata
            else (
                "piste_elevation_adjusted_resort_weather_cell"
                if altitude is not None else "resort_weather_cell_not_individual_piste"
            )
        ),
        "piste_elevation_used_m": altitude,
        "piste_elevation_used_status": "verified" if altitude is not None else "unavailable_not_used",
        "piste_length_used_m": model_length_proxy_m,
        "piste_length_used_status": "verified" if model_length_proxy_m is not None else "unavailable_not_used",
        "horizons": output,
        "skiability": {"physical": "modelled_probability", "operational": "unknown"},
        "operational_open_probability": None,
        "operational_status": "unknown_no_official_feed",
        "limitations": [
            "single_layer_degree_day_model",
            "no_piste_gps_geometry",
            "resort_weather_cell_shared_across_pistes",
            "unverified_piste_elevation_not_used_for_downscaling",
            "unverified_piste_length_not_used",
            "no_local_probability_calibration",
            "refreezing_assumed_to_fill_existing_pore_space",
            "melt_volume_removed_at_pre_melt_bulk_density",
        ] + (
            ["piste_depth_range_not_swe_measurement", "swe_derived_using_density_prior"]
            if initial_observation_metadata
            else ["synthetic_initial_swe", "no_fresh_sector_depth_observation"]
        )
    }
