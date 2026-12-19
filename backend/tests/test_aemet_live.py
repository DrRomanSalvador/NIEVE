from app.aemet_live import (
    normalize_station_observation,
    _validate_municipality_id,
    _validate_area,
)


def test_aemet_station_observation_preserves_native_time_and_units():
    row = normalize_station_observation({
        "idema": "1234A", "ubi": "Test station", "fint": "2026-12-19T12:00:00",
        "lat": "42.500", "lon": "-0.300", "alt": "1450",
        "ta": "2.4", "prec": "1.2", "vv": "3.0", "vmax": "8.0",
        "dv": "270", "hr": "85", "pres": "850.0",
    })
    assert row["station_id"] == "1234A"
    assert row["observed_at"] == "2026-12-19T12:00:00"
    assert row["temperature_c"] == 2.4
    assert row["precipitation_mm"] == 1.2
    assert row["wind_speed_ms"] == 3.0
    assert row["wind_gust_ms"] == 8.0
    assert row["station_elevation_m"] == 1450.0
    assert row["data_type"] == "STATION_OBSERVATION"


def test_aemet_missing_and_trace_values_are_not_zero():
    row = normalize_station_observation({"idema": "1234A", "prec": "Ip", "ta": None})
    assert row["precipitation_mm"] is None
    assert row["temperature_c"] is None
    assert row["missing_values_remain_null"] is True


def test_aemet_municipality_id_is_strictly_validated():
    assert _validate_municipality_id("22204") == "22204"
    try:
        _validate_municipality_id("2224")
    except ValueError as exc:
        assert "five_digits" in str(exc)
    else:
        raise AssertionError("invalid municipality code accepted")


def test_aemet_nivological_area_is_validated():
    assert _validate_area("arn1") == "arn1"
    try:
        _validate_area("../secret")
    except ValueError as exc:
        assert "area_code_invalid" in str(exc)
    else:
        raise AssertionError("invalid area code accepted")
