"""Source-faithful normalization of ECMWF AIFS Single forecast fields.

The decoder supplies nearest-gridpoint GRIB values. This module never interpolates
in time or space, never fills absent values, and keeps accumulation step bounds.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import math

AIFS_STEPS_HOURS = tuple(range(6, 361, 6))
PARAMETERS = ("2t", "tp", "sf", "ssrd", "10u", "10v")

def _utc(value):
    parsed = value if isinstance(value, datetime) else datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)

def normalize_aifs_rows(run: dict) -> list[dict]:
    if not isinstance(run, dict) or run.get("model_id") != "aifs-single" or run.get("model_family") != "AIFS":
        raise ValueError("aifs_single_run_required")
    issued = _utc(run.get("run_issued_at_utc"))
    values = run.get("values")
    if not isinstance(values, list):
        raise ValueError("aifs_values_missing")
    by_parameter = {name: {} for name in PARAMETERS}
    for raw in values:
        parameter = raw.get("parameter")
        if parameter not in by_parameter:
            continue
        lead = raw.get("step_end_hours")
        if isinstance(lead, bool) or not isinstance(lead, int) or lead not in AIFS_STEPS_HOURS:
            raise ValueError("aifs_lead_time_invalid")
        if raw.get("member_id") != "control":
            raise ValueError("aifs_single_member_invalid")
        if lead in by_parameter[parameter]:
            raise ValueError("aifs_duplicate_parameter_lead")
        number = raw.get("value")
        if isinstance(number, bool) or not isinstance(number, (int, float)) or not math.isfinite(float(number)):
            raise ValueError("aifs_value_invalid")
        expected_valid = issued + timedelta(hours=lead)
        supplied_valid = raw.get("valid_at_utc")
        if supplied_valid is not None and _utc(supplied_valid) != expected_valid:
            raise ValueError("aifs_valid_time_does_not_match_cycle_and_lead")
        by_parameter[parameter][lead] = raw
    for parameter, steps in by_parameter.items():
        if set(steps) != set(AIFS_STEPS_HOURS):
            raise ValueError(f"aifs_incomplete_{parameter}")

    mapping = {
        "2t": ("temperature", "K", "temperature_c", lambda x: x - 273.15),
        "tp": ("precipitation", "m", "precipitation_mm", lambda x: x * 1000.0),
        "sf": ("snow_water_equivalent", "m", "snow_water_equivalent_mm", lambda x: x * 1000.0),
        "ssrd": ("solar_radiation", "J m**-2", "solar_radiation_mj_m2", lambda x: x / 1_000_000.0),
        "10u": ("wind_u", "m s**-1", "wind_u_ms", float),
        "10v": ("wind_v", "m s**-1", "wind_v_ms", float),
    }
    output = []
    for parameter in PARAMETERS:
        variable, expected_units, domain_field, convert = mapping[parameter]
        for lead in AIFS_STEPS_HOURS:
            raw = by_parameter[parameter][lead]
            if str(raw.get("units", "")).strip() != expected_units:
                raise ValueError(f"aifs_units_unrecognized_{parameter}")
            valid = issued + timedelta(hours=lead)
            output.append({
                "source": "ECMWF_AIFS_SINGLE",
                "variable": variable,
                "domain_field": domain_field,
                "value": convert(float(raw["value"])),
                "unit": {"temperature":"degC","precipitation":"mm","snow_water_equivalent":"mm_w.e.","solar_radiation":"MJ_m-2","wind_u":"m_s-1","wind_v":"m_s-1"}[variable],
                "data_type": "FORECAST",
                "run_issued_at": issued.isoformat(),
                "valid_time": valid.isoformat(),
                "lead_time_hours": lead,
                "step": f"{int(raw.get('step_start_hours', 0))}-{lead}h",
                "step_start_hours": int(raw.get("step_start_hours", 0)),
                "step_end_hours": lead,
                "quality": "NEAREST_GRID_NODE_NO_INTERPOLATION",
                "grid_latitude": raw.get("grid_latitude"),
                "grid_longitude": raw.get("grid_longitude"),
                "grid_distance_km": raw.get("grid_distance_km"),
                "accumulation_semantics": raw.get("step_type") if parameter in {"tp", "sf", "ssrd"} else None,
            })
    wind_u = {row["lead_time_hours"]: row for row in output if row["variable"] == "wind_u"}
    wind_v = {row["lead_time_hours"]: row for row in output if row["variable"] == "wind_v"}
    for lead in AIFS_STEPS_HOURS:
        u, v = wind_u[lead], wind_v[lead]
        output.append({
            "source": "ECMWF_AIFS_SINGLE", "variable": "wind_speed",
            "domain_field": "wind_speed_ms",
            "value": math.hypot(u["value"], v["value"]), "unit": "m_s-1",
            "data_type": "FORECAST", "run_issued_at": u["run_issued_at"],
            "valid_time": u["valid_time"], "lead_time_hours": lead,
            "step": u["step"], "step_start_hours": u["step_start_hours"],
            "step_end_hours": lead, "quality": "DERIVED_FROM_AIFS_10U_10V_NO_INTERPOLATION",
            "grid_latitude": u["grid_latitude"], "grid_longitude": u["grid_longitude"],
            "grid_distance_km": u["grid_distance_km"], "accumulation_semantics": None,
        })
    return sorted(output, key=lambda row: (row["valid_time"], row["variable"]))
