"""NivoFusion-Pyrenees: experimental ensemble snowpack screening model.

All water-equivalent quantities are mm. This is a one-layer degree-day model,
not a multilayer snowpack model. Synthetic initial SWE is explicitly labelled.
"""
import numpy as np

HORIZONS = {"24h": 24, "48h": 48, "72h": 72, "7d": 168, "14d": 336}
MODEL_VERSION = "0.3.0"


def _finite(value, default=0.0):
    try:
        x = float(value)
        return x if np.isfinite(x) else default
    except (TypeError, ValueError):
        return default


def _sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30.0, 30.0)))


def _quantiles(x):
    q = np.percentile(x, [10, 50, 90])
    return {"p10": float(q[0]), "p50": float(q[1]), "p90": float(q[2])}


def partition_precipitation(precip_mm, rain_mm, snowfall_cm, air_temp_c):
    """Return solid/liquid SWE inputs in mm, without exceeding total precip."""
    precip = max(0.0, _finite(precip_mm))
    rain = max(0.0, _finite(rain_mm))
    snow_signal = max(0.0, _finite(snowfall_cm))  # cm of fresh snow
    air_temp = np.asarray(air_temp_c, dtype=float)
    snow_swe_signal = snow_signal  # 1 cm x 100 kg/m3 = 1 mm SWE
    if precip > 0.0:
        phase_from_snow = np.clip(snow_swe_signal / precip, 0.0, 1.0)
        phase_from_temp = _sigmoid((1.0 - air_temp) * 1.55)
        solid_fraction = np.clip(0.65 * phase_from_temp + 0.35 * phase_from_snow, 0.0, 1.0)
        observed_rain = min(rain, precip)
        solid = np.minimum(precip - observed_rain, precip * solid_fraction)
        liquid = precip - solid
    else:
        solid = np.full_like(air_temp, snow_swe_signal, dtype=float)
        liquid = np.zeros_like(air_temp, dtype=float)
    return solid, liquid


def simulate(piste, weather, members=500, seed=17):
    """Simulate hourly ensemble trajectories; return physical, not operational, metrics."""
    n = min(len(weather), max(HORIZONS.values()))
    if n < max(HORIZONS.values()):
        raise ValueError("weather must contain 336 hourly steps for all five horizons")
    members = int(np.clip(members, 100, 5000))
    rng = np.random.default_rng(seed + sum(map(ord, piste.id)))
    altitude = (piste.upper_m + piste.lower_m) / 2.0

    # Synthetic prior only: no local snow-depth/SWE observation is ingested.
    initial_swe = np.clip(rng.normal(180.0 + max(0.0, altitude - 1600.0) * 0.35,
                                     65.0, members), 5.0, 500.0)
    swe = initial_swe.copy()
    density = np.clip(rng.normal(0.32, 0.035, members), 0.22, 0.45)  # kg/L
    ros_rain_cum = np.zeros(members)
    melt_cum = np.zeros(members)
    drained_cum = np.zeros(members)
    # AR(1) temperature forecast-error component; uncertainty grows with lead time.
    temp_bias = np.zeros(members)
    output = {}

    lower_penalty = max(0.0, (1750.0 - piste.lower_m) / 350.0)
    length_penalty = max(0.0, ((piste.length_m or 1000.0) - 1800.0) / 1800.0)
    min_depth_cm = 12.0 + 5.0 * lower_penalty + 2.0 * length_penalty
    min_swe_mm = 25.0 + 8.0 * lower_penalty

    for hour, forcing in enumerate(weather[:n], start=1):
        lead_days = hour / 24.0
        temp_forecast = _finite(forcing.get("temperature_c"), 0.0)
        temp_bias = 0.88 * temp_bias + rng.normal(0.0, 0.12 + 0.035 * np.sqrt(lead_days), members)
        air_temp = temp_forecast - 0.0065 * (altitude - 1900.0) + temp_bias
        # A modest hourly perturbation represents unresolved local/forecast error.
        air_temp += rng.normal(0.0, 0.25 + 0.035 * np.sqrt(lead_days), members)

        precip = max(0.0, _finite(forcing.get("precip_mm"), 0.0))
        rain_obs = max(0.0, _finite(forcing.get("rain_mm"), 0.0))
        snowfall_cm = max(0.0, _finite(forcing.get("snowfall_cm"), 0.0))
        radiation = max(0.0, _finite(forcing.get("radiation_wm2"), 0.0))

        # Precipitation phase: air temperature is a proxy for wet-bulb temperature.
        # Open-Meteo snowfall is used as phase evidence, not added on top of total precip.
        solid_input, liquid_input = partition_precipitation(precip, rain_obs, snowfall_cm, air_temp)

        # Fresh snow density rises near melting; mass is SWE, not snow depth.
        fresh_density = np.clip(0.075 + 0.012 * np.maximum(air_temp, -12.0), 0.055, 0.20)
        new_snow_depth_cm = solid_input / np.maximum(fresh_density, 0.055) / 10.0
        old_depth_cm = swe / np.maximum(density, 0.12) / 10.0
        total_depth_cm = old_depth_cm + new_snow_depth_cm
        density = np.clip((density * old_depth_cm + fresh_density * new_snow_depth_cm) /
                          np.maximum(total_depth_cm, 0.1), 0.12, 0.55)

        # Degree-day + shortwave melt proxy (mm SWE/hour); capped by available SWE.
        degree_day_melt = np.maximum(air_temp, 0.0) * (3.0 / 24.0)
        shortwave_melt = radiation * 0.00075
        rain_heat_melt = liquid_input * np.maximum(air_temp, 0.0) * 0.003
        potential_melt = np.maximum(0.0, degree_day_melt + shortwave_melt + rain_heat_melt)
        melt = np.minimum(swe + solid_input, potential_melt)

        # Rain-on-snow: only rain falling onto an existing/new snowpack is counted.
        pack_before_water = np.maximum(0.0, swe + solid_input - melt)
        rain_on_snow = np.where(pack_before_water >= 5.0, liquid_input, 0.0)
        ros_rain_cum += rain_on_snow

        # Simple liquid-water retention/refreezing/drainage reservoir.
        liquid_pool = rain_on_snow + melt
        refreeze_fraction = np.clip(np.maximum(-air_temp, 0.0) * 0.035, 0.0, 0.45)
        refrozen = liquid_pool * refreeze_fraction
        retention_capacity = 0.05 * pack_before_water
        retained = np.minimum(liquid_pool - refrozen, retention_capacity)
        drained = np.maximum(0.0, liquid_pool - refrozen - retained)
        swe = np.maximum(0.0, swe + solid_input - melt + refrozen + retained)
        melt_cum += melt
        drained_cum += drained

        # Time-dependent compaction proxy; no wind redistribution or stratigraphy.
        density = np.clip(density + np.maximum(air_temp, -8.0) * 0.00012 + 0.000015,
                          0.12, 0.58)

        if hour in HORIZONS.values():
            key = next(k for k, v in HORIZONS.items() if v == hour)
            depth_cm = swe / np.maximum(density, 0.12) / 10.0
            # Event probability is the fraction of ensemble members meeting explicit criteria.
            ros_threshold = np.maximum(5.0, 0.08 * initial_swe)
            ros_event = (ros_rain_cum >= ros_threshold) & (initial_swe >= 10.0)
            ros_risk = float(np.mean(ros_event))
            severe_ros = ros_rain_cum >= np.maximum(20.0, 0.25 * initial_swe)
            physical_ok = (depth_cm >= min_depth_cm) & (swe >= min_swe_mm) & (~severe_ros)
            continuity = float(np.mean(physical_ok))
            output[key] = {
                "swe_mm": _quantiles(swe),
                "snow_depth_cm": _quantiles(depth_cm),
                "physical_continuity_probability": continuity,
                "physical_continuity_criteria": {
                    "minimum_depth_cm": round(min_depth_cm, 1),
                    "minimum_swe_mm": round(min_swe_mm, 1),
                    "ros_event_excluded": True
                },
                "ros_risk_probability": ros_risk,
                "ros_rain_on_snow_mm": _quantiles(ros_rain_cum),
                "liquid_water_drainage_mm": _quantiles(drained_cum),
                "melt_mm": _quantiles(melt_cum),
                "uncertainty": "very_high" if hour > 168 else "high",
                "confidence": "low_unvalidated",
                "uncertainty_drivers": ["synthetic_initial_swe", "no_local_observations",
                                        "no_local_calibration", "single_station_weather_grid"],
                "ensemble_members": members
            }

    return {
        "piste_id": piste.id, "piste_name": piste.name, "resort": piste.resort,
        "sector": piste.sector, "difficulty": piste.difficulty,
        "geometry_source": "synthetic_sector_proxy",
        "elevation_source": "approximate_catalog_band",
        "initial_swe_status": "synthetic_unobserved_prior",
        "model_version": MODEL_VERSION,
        "horizons": output,
        "skiability": {"physical": "modelled_probability", "operational": "unknown"},
        "operational_open_probability": None,
        "operational_status": "unknown_no_official_feed",
        "limitations": ["single_layer_degree_day_model", "synthetic_initial_swe",
                        "no_piste_gps_geometry", "no_local_snow_observations",
                        "no_local_probability_calibration"]
    }
