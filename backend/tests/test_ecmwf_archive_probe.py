from datetime import datetime, timedelta
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from probe_open_meteo_single_runs import REQUIRED_FOR_ENGINE, _post_initialization_forcing


def _hourly(run: str, valid_hours: int) -> dict:
    start = datetime.strptime(run, "%Y-%m-%dT%H:%M")
    times = [(start + timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(336)]
    hourly = {"time": times}
    for key in REQUIRED_FOR_ENGINE:
        values = [1.0] * 336
        values[0] = None  # Accumulation at t0 belongs to the preceding hour.
        for index in range(valid_hours + 1, 336):
            values[index] = None
        hourly[key] = values
    return hourly


def test_ecmwf_00_and_12_cycles_accept_335_post_initialisation_hours():
    for run in ("2025-01-15T00:00", "2025-01-15T12:00"):
        result = _post_initialization_forcing(_hourly(run, 335), run)
        assert result["complete"] is True
        assert result["expected_hour_count"] == 335
        assert result["valid_hour_count"] == 335
        expected_first = "01:00" if run.endswith("T00:00") else "13:00"
        expected_last = "23:00" if run.endswith("T00:00") else "11:00"
        assert result["first_valid_time_utc"].split("T")[1] == expected_first
        assert result["last_valid_time_utc"].split("T")[1] == expected_last


def test_ecmwf_06_and_18_cycles_accept_144_post_initialisation_hours():
    for run in ("2025-01-15T06:00", "2025-01-15T18:00"):
        result = _post_initialization_forcing(_hourly(run, 144), run)
        assert result["complete"] is True
        assert result["expected_hour_count"] == 144
        assert result["valid_hour_count"] == 144
        expected_first = "07:00" if run.endswith("T06:00") else "19:00"
        expected_last = "06:00" if run.endswith("T06:00") else "18:00"
        assert result["first_valid_time_utc"].split("T")[1] == expected_first
        assert result["last_valid_time_utc"].split("T")[1] == expected_last


def test_ecmwf_archive_probe_rejects_internal_gap_without_imputation():
    hourly = _hourly("2025-01-15T00:00", 335)
    hourly["snowfall"][100] = None
    result = _post_initialization_forcing(hourly, "2025-01-15T00:00")
    assert result["complete"] is False
    assert result["valid_hour_count"] == 334


def test_ecmwf_archive_probe_rejects_non_hourly_time_axis():
    from probe_open_meteo_single_runs import _validate_payload

    run = "2025-01-15T00:00"
    hourly = _hourly(run, 335)
    hourly["time"][50] = "2025-01-17T02:30"
    for key in REQUIRED_FOR_ENGINE:
        hourly[key][50] = 1.0
    payload = {"hourly": hourly}
    import pytest
    with pytest.raises(RuntimeError, match="not_hourly_contiguous"):
        _validate_payload(payload, run)


def test_ecmwf_archive_request_retries_transport_timeouts(monkeypatch):
    import time
    from probe_open_meteo_single_runs import _request_with_retry

    class FakeRequestException(Exception):
        pass

    class FakeResponse:
        status_code = 200
        headers = {}

    class FakeRequests:
        RequestException = FakeRequestException

        def __init__(self):
            self.calls = 0

        def get(self, url, params, timeout):
            self.calls += 1
            if self.calls < 3:
                raise FakeRequestException("temporary read timeout")
            return FakeResponse()

    monkeypatch.setattr(time, "sleep", lambda _seconds: None)
    fake = FakeRequests()
    response, attempts, error = _request_with_retry(fake, "https://example.invalid", {})
    assert response.status_code == 200
    assert attempts == 3
    assert error is None
    assert fake.calls == 3
