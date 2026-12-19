from datetime import datetime, timedelta, timezone

import pytest

from app.ecmwf_aifs_weather import build_aifs_hourly_weather


def _rows():
    rows = []
    common = {
        "member_id": "control",
        "grid_latitude": 42.75,
        "grid_longitude": -0.25,
        "grid_distance_km": 4.0,
        "spatial_support": "NEAREST_ECMWF_0P25_GRID_NODE_NO_INTERPOLATION",
    }
    for parameter, units, value in (
        ("2t", "K", 273.15),
        ("10u", "m s**-1", 3.0),
        ("10v", "m s**-1", 4.0),
    ):
        for step in range(0, 361, 6):
            rows.append({
                **common, "parameter": parameter, "step_start_hours": 0,
                "step_end_hours": step,
                "valid_at_utc": (datetime(2026, 12, 19, tzinfo=timezone.utc) + timedelta(hours=step)).isoformat(),
                "value": value, "units": units,
            })
    for parameter, units, value in (
        ("tp", "kg m**-2", 6.0),
        ("sf", "kg m**-2", 3.0),
        ("ssrd", "J m**-2", 21600000.0),
    ):
        for end in range(6, 361, 6):
            rows.append({
                **common, "parameter": parameter, "step_start_hours": end - 6,
                "step_end_hours": end,
                "valid_at_utc": (datetime(2026, 12, 19, tzinfo=timezone.utc) + __import__("datetime").timedelta(hours=end)).isoformat(),
                "value": value, "units": units,
            })
    return rows


def _build(rows=None):
    return build_aifs_hourly_weather(
        _rows() if rows is None else rows,
        run_issued_at_utc=datetime(2026, 12, 19, 0, tzinfo=timezone.utc),
        retrieved_at_utc=datetime(2026, 12, 19, 1, tzinfo=timezone.utc),
        raw_sha256="a" * 64,
        license_status="CC_BY_4_0_COMMERCIAL_REUSE_WITH_ATTRIBUTION_TERMS_TEXT_EXTRACT_CAPTURED",
        attribution="This service is based on data and products of ECMWF.",
        expected_latitude=42.77,
        expected_longitude=-0.36,
    )


def test_aifs_six_hourly_fields_produce_exactly_336_hourly_rows():
    result = _build()
    assert len(result["data"]) == 336
    assert result["data"][0]["time"] == "2026-12-19T01:00:00+00:00"
    assert result["data"][-1]["time"] == "2027-01-02T00:00:00+00:00"
    first = result["data"][0]
    assert first["temperature_c"] == pytest.approx(0.0)
    assert first["precip_mm"] == pytest.approx(1.0)
    assert first["snowfall_cm"] == pytest.approx(0.5)
    assert first["rain_mm"] == pytest.approx(0.5)
    assert first["wind_kmh"] == pytest.approx(18.0)
    assert first["radiation_wm2"] == pytest.approx(1000.0)
    assert result["metadata"]["source"] == "ecmwf_aifs_single"
    assert result["metadata"]["synthetic"] is False
    assert result["metadata"]["native_temporal_resolution_hours"] == 6


def test_aifs_fails_closed_when_one_six_hour_accumulation_is_missing():
    rows = [row for row in _rows() if not (row["parameter"] == "tp" and row["step_end_hours"] == 18)]
    with pytest.raises(ValueError, match="tp_six_hour_accumulation_incomplete"):
        _build(rows)


def test_aifs_fails_closed_when_point_is_outside_spatial_support():
    rows = _rows()
    rows[0]["grid_distance_km"] = 25.1
    with pytest.raises(ValueError, match="outside_spatial_support"):
        _build(rows)


def test_aifs_fails_closed_when_snowfall_exceeds_total_precipitation():
    rows = _rows()
    for row in rows:
        if row["parameter"] == "sf":
            row["value"] = 9.0
    with pytest.raises(ValueError, match="snowfall_exceeds_total_precipitation"):
        _build(rows)

def test_aifs_cumulative_accumulations_are_differenced_before_hourly_allocation():
    rows = _rows()
    rates = {"tp": 6.0, "sf": 3.0, "ssrd": 21600000.0}
    for row in rows:
        parameter = row["parameter"]
        if parameter in rates:
            row["step_start_hours"] = 0
            row["value"] = rates[parameter] * (row["step_end_hours"] / 6.0)
    result = _build(rows)
    first = result["data"][0]
    assert first["precip_mm"] == pytest.approx(1.0)
    assert first["snowfall_cm"] == pytest.approx(0.5)
    assert first["rain_mm"] == pytest.approx(0.5)
    assert first["radiation_wm2"] == pytest.approx(1000.0)


def test_aifs_rejects_mixed_accumulation_period_conventions():
    rows = _rows()
    for row in rows:
        if row["parameter"] == "tp" and row["step_end_hours"] == 12:
            row["step_start_hours"] = 0
    with pytest.raises(ValueError, match="tp_accumulation_period_inconsistent"):
        _build(rows)


def test_aifs_rejects_decreasing_cumulative_precipitation_with_step_diagnostic():
    rows = _rows()
    for row in rows:
        if row["parameter"] == "tp":
            row["step_start_hours"] = 0
            row["value"] = 6.0 * (row["step_end_hours"] / 6.0)
            if row["step_end_hours"] == 12:
                row["value"] = 3.0
    with pytest.raises(
        ValueError,
        match=r"tp_cumulative_accumulation_decreased:step=12:previous=6:current=3",
    ):
        _build(rows)

def test_grib_step_range_overrides_inconsistent_start_step_metadata():
    from app.ecmwf_open_data import _step_start_from_range

    assert _step_start_from_range("30-36", 0, 36) == 30
    assert _step_start_from_range("0-36", 0, 36) == 0
    assert _step_start_from_range("6", 6, 6) == 6


def test_grib_step_range_rejects_mismatched_end_step():
    from app.ecmwf_open_data import _step_start_from_range

    with pytest.raises(ValueError, match="ecmwf_grib_step_range_inconsistent"):
        _step_start_from_range("30-35", 0, 36)

def test_aifs_ssrd_cumulative_counter_reset_is_recorded_and_rebased():
    rows = _rows()
    rates = {"tp": 6.0, "sf": 3.0, "ssrd": 21600000.0}
    for row in rows:
        parameter = row["parameter"]
        if parameter in rates:
            row["step_start_hours"] = 0
            row["value"] = rates[parameter] * (row["step_end_hours"] / 6.0)
    for row in rows:
        if row["parameter"] == "ssrd" and row["step_end_hours"] >= 24:
            row["value"] = 10800000.0 + (row["step_end_hours"] - 24) / 6.0 * 21600000.0
    result = _build(rows)
    assert result["data"][18]["radiation_wm2"] == pytest.approx(500.0)
    assert result["data"][24]["radiation_wm2"] == pytest.approx(1000.0)
    assert result["metadata"]["accumulation_reset_leads_hours"]["ssrd"] == [24]

def test_aifs_snowfall_excess_reports_exact_lead_and_hourly_amounts():
    rows = _rows()
    for row in rows:
        if row["parameter"] in {"tp", "sf"}:
            row["step_start_hours"] = 0
            rate = 6.0 if row["parameter"] == "tp" else 3.0
            row["value"] = rate * (row["step_end_hours"] / 6.0)
            if row["step_end_hours"] == 12:
                row["value"] = 6.0
    with pytest.raises(
        ValueError,
        match=r"aifs_snowfall_exceeds_total_precipitation:step=12:tp_mm_per_hour=0:sf_swe_mm_per_hour=0.5",
    ):
        _build(rows)

def test_aifs_tiny_snowfall_excess_is_capped_and_reported_as_roundoff():
    rows = _rows()
    for row in rows:
        if row["parameter"] == "sf" and row["step_end_hours"] == 6:
            row["value"] = 6.03
    result = _build(rows)
    first = result["data"][0]
    assert first["precip_mm"] == pytest.approx(1.0)
    assert first["snowfall_cm"] == pytest.approx(1.0)
    assert first["rain_mm"] == pytest.approx(0.0)
    assert result["metadata"]["snowfall_precipitation_roundoff_tolerance_mm_per_hour"] == pytest.approx(0.01)
    assert result["metadata"]["snowfall_precipitation_roundoff_adjustments"] == 1
    assert result["metadata"]["max_snowfall_precipitation_roundoff_delta_mm_per_hour"] == pytest.approx(0.005)

def test_aifs_tiny_cumulative_snowfall_decrease_is_zeroed_and_audited():
    rows = _rows()
    sf_values = {}
    for row in rows:
        if row["parameter"] == "sf":
            row["step_start_hours"] = 0
            step = row["step_end_hours"]
            value = 0.5 * step
            if step == 108:
                value = 75.0
            elif step == 114:
                value = 75.4863
            elif step == 120:
                value = 75.4844
            elif step >= 126:
                value = 76.0 + (step - 126) * 0.5
            row["value"] = value
            sf_values[step] = value
    for row in rows:
        if row["parameter"] == "tp":
            row["step_start_hours"] = 0
            row["value"] = sf_values[row["step_end_hours"]] + row["step_end_hours"] * 0.1
    result = _build(rows)
    assert result["data"][119]["snowfall_cm"] == pytest.approx(0.0)
    metadata = result["metadata"]
    assert metadata["cumulative_snowfall_roundoff_tolerance_mm"] == pytest.approx(0.01)
    assert metadata["cumulative_snowfall_roundoff_adjustments"] == 1
    assert metadata["cumulative_snowfall_roundoff_adjustment_leads_hours"] == [120]
    assert metadata["max_cumulative_snowfall_roundoff_delta_mm"] == pytest.approx(0.0019)


def test_aifs_material_cumulative_snowfall_decrease_still_fails_closed():
    rows = _rows()
    sf_values = {}
    for row in rows:
        if row["parameter"] == "sf":
            row["step_start_hours"] = 0
            step = row["step_end_hours"]
            value = 0.5 * step
            if step == 114:
                value = 75.4863
            elif step == 120:
                value = 75.0
            row["value"] = value
            sf_values[step] = value
    for row in rows:
        if row["parameter"] == "tp":
            row["step_start_hours"] = 0
            row["value"] = sf_values[row["step_end_hours"]] + row["step_end_hours"] * 0.1
    with pytest.raises(
        ValueError,
        match=r"sf_cumulative_accumulation_decreased:step=120:previous=75.4863:current=75",
    ):
        _build(rows)
