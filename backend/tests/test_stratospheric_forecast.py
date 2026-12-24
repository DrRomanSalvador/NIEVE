from datetime import datetime, timedelta, timezone
import math
import pytest

from app import stratospheric_forecast as sf


def _global_row(value_fn, n=1440):
    lats = [60.0] * n
    lons = [i * 360.0 / n for i in range(n)]
    values = [value_fn(lon) for lon in lons]
    return lats, lons, values


def test_zonal_mean_and_wave_numbers_use_full_global_latitude_circle():
    lats, lons, vals = _global_row(
        lambda lon: 12.0 + 4.0 * math.cos(math.radians(lon))
        + 2.0 * math.cos(math.radians(2 * lon))
    )
    result = sf.zonal_row_diagnostics(lats, lons, vals)
    assert result["zonal_mean"] == pytest.approx(12.0, abs=1e-8)
    assert result["wave1_amplitude"] == pytest.approx(4.0, abs=1e-8)
    assert result["wave2_amplitude"] == pytest.approx(2.0, abs=1e-8)
    assert result["n_grid_points"] == 1440
    assert result["longitude_coverage_deg"] > 359.0


def test_zonal_mean_rejects_partial_or_duplicate_longitude_coverage():
    lats, lons, vals = _global_row(lambda _: 10.0)
    with pytest.raises(ValueError, match="global_zonal_coverage"):
        sf.zonal_row_diagnostics(lats[:100], lons[:100], vals[:100])
    with pytest.raises(ValueError, match="duplicate_longitude"):
        sf.zonal_row_diagnostics(lats, [0.0] * len(lons), vals)


def test_zonal_mean_rejects_wrong_latitude():
    with pytest.raises(ValueError, match="target_latitude"):
        sf.zonal_row_diagnostics([55.0] * 1440, [i*0.25 for i in range(1440)],
                                 [1.0] * 1440)


def test_wind_reversal_is_labelled_as_forecast_signal_only():
    assert sf.classify_wind_reversal(-1.2) == "FORECAST_EASTERLY_WIND_REVERSAL_SIGNAL"
    assert sf.classify_wind_reversal(8.0) == "FORECAST_WESTERLY_WIND"


def test_bundle_requires_all_leads_and_global_support():
    values = []
    for step in sf.STEPS_HOURS:
        for param in ("u", "t", "z", "z_wave2"):
            units = {"u": "m s**-1", "t": "K", "z": "m", "z_wave2": "m"}[param]
            diagnostic = {
                "u": "ZONAL_MEAN_U_WIND_60N_10HPA",
                "t": "ZONAL_MEAN_TEMPERATURE_60N_10HPA",
                "z": "WAVE1_GEOPOTENTIAL_HEIGHT_AMPLITUDE_60N_10HPA",
                "z_wave2": "WAVE2_GEOPOTENTIAL_HEIGHT_AMPLITUDE_60N_10HPA",
            }[param]
            values.append({
                "lead_hours": step, "parameter": param, "latitude_deg": 60.0,
                "n_grid_points": 1440, "longitude_coverage_deg": 359.75,
                "value": 2.0, "units": units, "diagnostic": diagnostic,
                "valid_at_utc": (datetime.fromisoformat("2026-12-24T12:00:00+00:00")
                                 + timedelta(hours=step)).isoformat(),
            })
    bundle = {
        "status":"AVAILABLE","persistable":True,"source_id":sf.SOURCE_ID,
        "model_id":"gfs","stream":"pgrb2_0p25","product_type":"forecast",
        "run_issued_at_utc":"2026-12-24T12:00:00+00:00",
        "retrieved_at_utc":"2026-12-24T20:00:00+00:00","raw_sha256":"a"*64,"raw_bytes":123,
        "source_url":sf.SOURCE_URL,"transport_mirror":"nomads",
        "license_status":sf.LICENSE_STATUS,"attribution":sf.ATTRIBUTION,
        "spatial_support":"GLOBAL_ZONAL_CIRCLE_60N_10HPA","level_hpa":10,
        "values":values,
    }
    assert sf.validate_bundle(bundle) is bundle
    bundle["values"].pop()
    with pytest.raises(ValueError, match="fields_incomplete"):
        sf.validate_bundle(bundle)
