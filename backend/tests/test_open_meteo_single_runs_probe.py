import importlib.util
from datetime import datetime, timedelta
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "probe_open_meteo_single_runs.py"
SPEC = importlib.util.spec_from_file_location("open_meteo_single_runs_probe", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def _payload(run):
    start = datetime.strptime(run, "%Y-%m-%dT%H:%M")
    times = [(start + timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(336)]
    hourly = {"time": times}
    for name in MODULE.REQUESTED_VARIABLES:
        hourly[name] = [1.0] * len(times)
    return {"hourly": hourly}


def test_single_run_probe_requires_full_engine_forcing_but_not_optional_snow_depth():
    run = "2025-01-15T00:00"
    payload = _payload(run)
    payload["hourly"]["snow_depth"] = [None] * 336
    payload["hourly"]["wind_speed_10m"] = [None] * 336
    summaries, status = MODULE._validate_payload(payload, run)
    assert status == "ENGINE_FORCING_COMPLETE"
    assert summaries["snow_depth"]["nonnull_count"] == 0
    assert summaries["snow_depth"]["missing_count"] == 336


def test_single_run_probe_marks_missing_required_forcing_as_partial_without_imputation():
    run = "2025-01-15T06:00"
    payload = _payload(run)
    payload["hourly"]["rain"][12] = None
    summaries, status = MODULE._validate_payload(payload, run)
    assert status == "PARTIAL_ENGINE_FORCING"
    assert summaries["rain"]["nonnull_count"] == 335
    assert summaries["rain"]["missing_count"] == 1
    assert payload["hourly"]["rain"][12] is None


def test_single_run_probe_rejects_misaligned_or_non_initialised_time_axis():
    run = "2025-01-15T12:00"
    payload = _payload(run)
    payload["hourly"]["time"][0] = "2025-01-15T13:00"
    try:
        MODULE._validate_payload(payload, run)
    except RuntimeError as exc:
        assert "initialisation_mismatch" in str(exc)
    else:
        raise AssertionError("initialisation mismatch must fail")
