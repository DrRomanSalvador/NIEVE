"""Convert official six-hourly ECMWF AIFS Single fields into hourly engine forcing.

Instantaneous fields are linearly interpolated. Six-hour accumulated fields are
allocated uniformly over their explicitly decoded six-hour accumulation interval.
No values are synthesized when a source field or interval is missing.
"""
from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

INSTANT_PARAMETERS = ("2t", "10u", "10v")
ACCUMULATED_PARAMETERS = ("tp", "sf", "ssrd")
REQUIRED_PARAMETERS = frozenset((*INSTANT_PARAMETERS, *ACCUMULATED_PARAMETERS))
MAX_HORIZON_HOURS = 336
NATIVE_STEP_HOURS = 6
CUMULATIVE_SF_ROUNDOFF_TOLERANCE_MM = 0.01


def _utc(value: str | datetime, field: str) -> datetime:
    parsed = value if isinstance(value, datetime) else datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{field}_must_be_timezone_aware")
    return parsed.astimezone(timezone.utc)


def _finite(value, field: str) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{field}_must_be_finite")
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{field}_must_be_finite") from exc
    if not math.isfinite(result):
        raise ValueError(f"{field}_must_be_finite")
    return result


def _unit_value(row: dict, parameter: str) -> float:
    value = _finite(row.get("value"), parameter)
    unit = str(row.get("units", "")).strip().lower().replace("**", "^").replace(" ", "")
    if parameter == "2t":
        if unit not in {"k", "kelvin"}:
            raise ValueError("aifs_temperature_unit_unsupported")
        return value - 273.15
    if parameter in {"10u", "10v"}:
        if unit not in {"ms^-1", "m/s", "ms-1"}:
            raise ValueError("aifs_wind_unit_unsupported")
        return value
    if parameter in {"tp", "sf"}:
        if unit in {"kgm^-2", "kg/m^2", "mm"}:
            return value
        if unit in {"m", "mofwater"}:
            return value * 1000.0
        raise ValueError(f"aifs_{parameter}_unit_unsupported")
    if parameter == "ssrd":
        if unit not in {"jm^-2", "j/m^2"}:
            raise ValueError("aifs_radiation_unit_unsupported")
        return value
    raise ValueError("aifs_parameter_unsupported")


def build_aifs_hourly_weather(
    values: list[dict], *, run_issued_at_utc: str | datetime,
    retrieved_at_utc: str | datetime, raw_sha256: str,
    license_status: str, attribution: str,
    expected_latitude: float, expected_longitude: float,
    max_grid_distance_km: float = 25.0,
) -> dict:
    """Build exactly 336 consecutive hourly forcing rows from AIFS Single.

    Snowfall water equivalent (mm) is mapped to fresh-snow depth (cm) with the
    engine's explicit 100 kg m-3 prior (1 mm SWE ~= 1 cm fresh snow). Rain is
    the non-negative residual of total precipitation minus snowfall SWE.
    """
    cycle = _utc(run_issued_at_utc, "run_issued_at_utc")
    retrieved = _utc(retrieved_at_utc, "retrieved_at_utc")
    if not isinstance(raw_sha256, str) or len(raw_sha256) != 64 or any(c not in "0123456789abcdef" for c in raw_sha256):
        raise ValueError("aifs_raw_sha256_invalid")
    if not isinstance(license_status, str) or not license_status.strip() or not isinstance(attribution, str) or not attribution.strip():
        raise ValueError("aifs_licence_provenance_missing")
    expected_latitude = _finite(expected_latitude, "expected_latitude")
    expected_longitude = _finite(expected_longitude, "expected_longitude")
    max_grid_distance_km = _finite(max_grid_distance_km, "max_grid_distance_km")
    if not -90 <= expected_latitude <= 90 or not -180 <= expected_longitude <= 180 or max_grid_distance_km <= 0:
        raise ValueError("aifs_expected_coordinates_invalid")

    by_parameter: dict[str, dict[int, dict]] = {name: {} for name in REQUIRED_PARAMETERS}
    grid_points = set()
    for row in values:
        if not isinstance(row, dict):
            raise ValueError("aifs_value_row_invalid")
        parameter = str(row.get("parameter", ""))
        if parameter not in REQUIRED_PARAMETERS or str(row.get("member_id")) != "control":
            continue
        start = int(row.get("step_start_hours", -1))
        end = int(row.get("step_end_hours", -1))
        if end in by_parameter[parameter]:
            raise ValueError("aifs_duplicate_parameter_step")
        if start < 0 or end < start or end > 360:
            raise ValueError("aifs_step_range_invalid")
        valid_at = _utc(row.get("valid_at_utc"), "valid_at_utc")
        if valid_at != cycle + timedelta(hours=end):
            raise ValueError("aifs_valid_time_does_not_match_lead")
        distance = _finite(row.get("grid_distance_km"), "grid_distance_km")
        grid_lat = _finite(row.get("grid_latitude"), "grid_latitude")
        grid_lon = _finite(row.get("grid_longitude"), "grid_longitude")
        if distance > max_grid_distance_km:
            raise ValueError("aifs_grid_point_outside_spatial_support")
        grid_points.add((round(grid_lat, 6), round(grid_lon, 6)))
        by_parameter[parameter][end] = row
    if len(grid_points) != 1:
        raise ValueError("aifs_grid_point_inconsistent")
    for parameter in INSTANT_PARAMETERS:
        if not set(range(0, 361, 6)).issubset(by_parameter[parameter]):
            raise ValueError(f"aifs_{parameter}_six_hour_coverage_incomplete")
    accumulation_modes = {}
    for parameter in ACCUMULATED_PARAMETERS:
        starts = []
        for end in range(6, 361, 6):
            row = by_parameter[parameter].get(end)
            if row is None:
                raise ValueError(f"aifs_{parameter}_six_hour_accumulation_incomplete")
            starts.append(int(row.get("step_start_hours", -1)))
        if all(start == 0 for start in starts):
            accumulation_modes[parameter] = "cumulative_from_forecast_start"
        elif all(start == end - 6 for start, end in zip(starts, range(6, 361, 6))):
            accumulation_modes[parameter] = "six_hour_interval"
        else:
            raise ValueError(f"aifs_{parameter}_accumulation_period_inconsistent")

    instant = {
        parameter: {step: _unit_value(row, parameter) for step, row in by_parameter[parameter].items()}
        for parameter in INSTANT_PARAMETERS
    }
    accumulated = {
        parameter: {end: _unit_value(row, parameter) for end, row in by_parameter[parameter].items()}
        for parameter in ACCUMULATED_PARAMETERS
    }
    rows = []
    accumulation_resets = {parameter: [] for parameter in ACCUMULATED_PARAMETERS}
    snowfall_roundoff_adjustment_leads = []
    max_snowfall_roundoff_delta_mm_per_hour = 0.0
    cumulative_sf_roundoff_adjustment_leads = []
    max_cumulative_sf_roundoff_delta_mm = 0.0
    for hour in range(1, MAX_HORIZON_HOURS + 1):
        lower = ((hour - 1) // NATIVE_STEP_HOURS) * NATIVE_STEP_HOURS
        upper = lower + NATIVE_STEP_HOURS
        fraction = (hour - lower) / NATIVE_STEP_HOURS
        temperature = instant["2t"][lower] + (instant["2t"][upper] - instant["2t"][lower]) * fraction
        u_wind = instant["10u"][lower] + (instant["10u"][upper] - instant["10u"][lower]) * fraction
        v_wind = instant["10v"][lower] + (instant["10v"][upper] - instant["10v"][lower]) * fraction
        interval_amounts = {}
        for parameter in ACCUMULATED_PARAMETERS:
            current = accumulated[parameter][upper]
            if accumulation_modes[parameter] == "cumulative_from_forecast_start":
                previous = accumulated[parameter][lower] if lower else 0.0
                amount = current - previous
                if amount < -1e-6:
                    if parameter == "ssrd":
                        # SSRD accumulations can reset at forecast-day boundaries.
                        # Record the reset once at the native lead and use the
                        # post-reset accumulation for this six-hour interval.
                        if upper not in accumulation_resets[parameter]:
                            accumulation_resets[parameter].append(upper)
                        amount = current
                    elif parameter == "sf" and -amount <= CUMULATIVE_SF_ROUNDOFF_TOLERANCE_MM:
                        # AIFS snowfall SWE is cumulative; tolerate only tiny
                        # sub-centimetric numeric decreases and audit each lead.
                        if upper not in cumulative_sf_roundoff_adjustment_leads:
                            cumulative_sf_roundoff_adjustment_leads.append(upper)
                        max_cumulative_sf_roundoff_delta_mm = max(
                            max_cumulative_sf_roundoff_delta_mm, -amount
                        )
                        amount = 0.0
                    else:
                        raise ValueError(f"aifs_{parameter}_cumulative_accumulation_decreased:step={upper}:previous={previous:.6g}:current={current:.6g}")
                amount = max(0.0, amount)
            else:
                amount = current
                if amount < -1e-6:
                    raise ValueError(f"aifs_{parameter}_interval_accumulation_negative")
                amount = max(0.0, amount)
            interval_amounts[parameter] = amount
        precip_mm = interval_amounts["tp"] / NATIVE_STEP_HOURS
        snowfall_swe_mm = interval_amounts["sf"] / NATIVE_STEP_HOURS
        snowfall_roundoff_delta = max(0.0, snowfall_swe_mm - precip_mm)
        if snowfall_roundoff_delta > 0.01:
            raise ValueError(
                f"aifs_snowfall_exceeds_total_precipitation:step={upper}:"
                f"tp_mm_per_hour={precip_mm:.8g}:sf_swe_mm_per_hour={snowfall_swe_mm:.8g}"
            )
        if snowfall_roundoff_delta > 0:
            if upper not in snowfall_roundoff_adjustment_leads:
                snowfall_roundoff_adjustment_leads.append(upper)
            max_snowfall_roundoff_delta_mm_per_hour = max(
                max_snowfall_roundoff_delta_mm_per_hour, snowfall_roundoff_delta
            )
            snowfall_swe_mm = precip_mm
        radiation_wm2 = interval_amounts["ssrd"] / (NATIVE_STEP_HOURS * 3600.0)
        rows.append({
            "time": (cycle + timedelta(hours=hour)).isoformat(),
            "temperature_c": temperature,
            "precip_mm": precip_mm,
            "rain_mm": max(0.0, precip_mm - snowfall_swe_mm),
            "snowfall_cm": snowfall_swe_mm,
            "wind_kmh": math.hypot(u_wind, v_wind) * 3.6,
            "radiation_wm2": radiation_wm2,
        })
    if len(rows) != MAX_HORIZON_HOURS:
        raise ValueError("aifs_hourly_horizon_invalid")
    grid_latitude, grid_longitude = next(iter(grid_points))
    max_distance = max(_finite(row.get("grid_distance_km"), "grid_distance_km") for row in values
                       if isinstance(row, dict) and row.get("parameter") in REQUIRED_PARAMETERS)
    return {
        "data": rows,
        "metadata": {
            "source": "ecmwf_aifs_single",
            "source_id": "ECMWF_OPEN_DATA",
            "provider": "ECMWF AIFS Single",
            "source_url": "https://www.ecmwf.int/en/forecasts/datasets/aifs-machine-learning-data",
            "run_issued_at_utc": cycle.isoformat(),
            "fetched_at": retrieved.isoformat(),
            "snapshot_at": retrieved.isoformat(),
            "forecast_horizon_hours": 360,
            "native_temporal_resolution_hours": 6,
            "derived_hourly_rows": MAX_HORIZON_HOURS,
            "hourly_derivation": "linear_interpolation_for_instantaneous_fields; uniform_allocation_of_native_6h_accumulations",
            "accumulation_reset_leads_hours": accumulation_resets,
            "snowfall_precipitation_roundoff_tolerance_mm_per_hour": 0.01,
            "snowfall_precipitation_roundoff_adjustments": len(snowfall_roundoff_adjustment_leads),
            "snowfall_precipitation_roundoff_adjustment_leads_hours": snowfall_roundoff_adjustment_leads,
            "max_snowfall_precipitation_roundoff_delta_mm_per_hour": max_snowfall_roundoff_delta_mm_per_hour,
            "cumulative_snowfall_roundoff_tolerance_mm": CUMULATIVE_SF_ROUNDOFF_TOLERANCE_MM,
            "cumulative_snowfall_roundoff_adjustments": len(cumulative_sf_roundoff_adjustment_leads),
            "cumulative_snowfall_roundoff_adjustment_leads_hours": cumulative_sf_roundoff_adjustment_leads,
            "max_cumulative_snowfall_roundoff_delta_mm": max_cumulative_sf_roundoff_delta_mm,
            "snowfall_depth_prior": "1_mm_SWE_to_1_cm_fresh_snow_at_100_kg_m3",
            "coordinates": {"latitude": expected_latitude, "longitude": expected_longitude},
            "grid_point": {"latitude": grid_latitude, "longitude": grid_longitude,
                           "max_distance_km": max_distance},
            "raw_sha256": raw_sha256,
            "license": license_status,
            "attribution": attribution,
            "synthetic": False,
            "stale": False,
            "is_live": True,
        },
        "raw_payload_bytes": None,
    }
