from datetime import datetime, timezone
import pytest

from app.aifs_series import AIFS_STEPS_HOURS, normalize_aifs_rows

@pytest.fixture
def aifs_fixture_run():
    units = {"2t":"K","tp":"m","sf":"m","ssrd":"J m**-2","10u":"m s**-1","10v":"m s**-1"}
    rows = []
    for parameter, unit in units.items():
        for lead in AIFS_STEPS_HOURS:
            rows.append({
                "parameter": parameter, "units": unit, "value": 273.15 if parameter == "2t" else 1.0,
                "step_start_hours": lead - 6, "step_end_hours": lead,
                "step_type": "accum" if parameter in {"tp","sf","ssrd"} else "instant",
                "valid_at_utc": (datetime(2026,12,19,tzinfo=timezone.utc) + __import__("datetime").timedelta(hours=lead)).isoformat(),
                "member_id": "control", "grid_latitude": 42.7, "grid_longitude": -0.3,
                "grid_distance_km": 1.0,
            })
    return {"model_id":"aifs-single","model_family":"AIFS","run_issued_at_utc":"2026-12-19T00:00:00Z","values":rows}

def test_aifs_normalizes_exactly_60_steps_without_interpolation(aifs_fixture_run):
    rows = normalize_aifs_rows(aifs_fixture_run)
    assert len(rows) == 420
    assert {r["lead_time_hours"] for r in rows} == set(AIFS_STEPS_HOURS)
    assert len({r["valid_time"] for r in rows}) == 60
    assert len([r for r in rows if r["variable"] == "wind_speed"]) == 60
    assert all(r["data_type"] == "FORECAST" for r in rows)
    assert all(r["quality"] == "NEAREST_GRID_NODE_NO_INTERPOLATION" for r in rows if r["variable"] != "wind_speed")
    assert all(r["quality"] == "DERIVED_FROM_AIFS_10U_10V_NO_INTERPOLATION" for r in rows if r["variable"] == "wind_speed")
    temperature = next(r for r in rows if r["variable"] == "temperature")
    assert temperature["value"] == pytest.approx(0.0)
    assert temperature["valid_time"] == "2026-12-19T06:00:00+00:00"

def test_aifs_missing_lead_is_not_filled(aifs_fixture_run):
    aifs_fixture_run["values"] = [r for r in aifs_fixture_run["values"] if not (r["parameter"] == "2t" and r["step_end_hours"] == 12)]
    with pytest.raises(ValueError, match="aifs_incomplete_2t"):
        normalize_aifs_rows(aifs_fixture_run)

def test_aifs_rejects_unrecognized_units(aifs_fixture_run):
    aifs_fixture_run["values"][0]["units"] = "unknown"
    with pytest.raises(ValueError, match="aifs_units_unrecognized"):
        normalize_aifs_rows(aifs_fixture_run)
