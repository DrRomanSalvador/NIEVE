import asyncio
from datetime import datetime, timezone

import pytest

from app import ecmwf_open_data as ecmwf


def _value(member, parameter, step, *, distance=4.0):
    return {
        "member_id": str(member), "parameter": parameter,
        "step_start_hours": 0, "step_end_hours": step,
        "valid_at_utc": "2026-12-15T12:00:00+00:00",
        "value": 273.15, "units": "K",
        "grid_latitude": 42.75, "grid_longitude": -0.25,
        "grid_distance_km": distance,
        "spatial_support": "NEAREST_ECMWF_0P25_GRID_NODE_NO_INTERPOLATION",
    }


def _bundle():
    runs = []
    for model, stream, product_type, rows in (
        ("ifs", "oper", "fc", [_value("control", "2t", 24)]),
        ("aifs-single", "oper", "fc", [_value("control", "2t", 24)]),
        ("ifs", "enfo", "ef", [_value("1", "2t", 24)]),
    ):
        runs.append({
            "model_id": model, "model_family": "IFS" if model == "ifs" else "AIFS",
            "stream": stream, "product_type": product_type,
            "run_issued_at_utc": "2026-12-15T00:00:00+00:00",
            "retrieved_at_utc": "2026-12-15T01:00:00+00:00",
            "raw_sha256": "a" * 64, "values": rows,
        })
    return {"status": "AVAILABLE", "source_id": ecmwf.SOURCE_ID, "runs": runs}


def test_validate_bundle_accepts_three_separate_products():
    assert ecmwf.validate_ecmwf_bundle(_bundle())["status"] == "AVAILABLE"


def test_validate_bundle_rejects_non_finite_values():
    bundle = _bundle()
    bundle["runs"][0]["values"][0]["value"] = float("nan")
    with pytest.raises(ValueError, match="non_finite"):
        ecmwf.validate_ecmwf_bundle(bundle)


def test_validate_bundle_rejects_duplicate_values():
    bundle = _bundle()
    bundle["runs"][0]["values"].append(dict(bundle["runs"][0]["values"][0]))
    with pytest.raises(ValueError, match="duplicate_forecast_value"):
        ecmwf.validate_ecmwf_bundle(bundle)


def test_validate_bundle_rejects_nearest_node_outside_support():
    bundle = _bundle()
    bundle["runs"][0]["values"][0]["grid_distance_km"] = 25.1
    with pytest.raises(ValueError, match="outside_spatial_support"):
        ecmwf.validate_ecmwf_bundle(bundle)


def test_naive_cycle_is_explicitly_interpreted_as_utc():
    result = ecmwf._utc_datetime(datetime(2026, 12, 15, 6), "cycle")
    assert result == datetime(2026, 12, 15, 6, tzinfo=timezone.utc)


def test_cycle_mismatch_prevents_any_download():
    cycle = datetime(2026, 12, 15, 0, tzinfo=timezone.utc)

    class Client:
        def __init__(self, model):
            self.model = model

        def latest(self, **request):
            if request["stream"] == "enfo":
                return cycle.replace(hour=6)
            return cycle

        def retrieve(self, **request):
            raise AssertionError("download must not run when cycles differ")

    result = asyncio.run(ecmwf.fetch_ecmwf_open_data(
        42.77, -0.36, client_factory=Client, now=cycle.replace(hour=7),
    ))
    assert result["status"] == "CYCLE_MISMATCH"
    assert result["persistable"] is False


def test_same_cycle_fetches_ifs_aifs_and_full_50_member_ensemble():
    cycle = datetime(2026, 12, 15, 0, tzinfo=timezone.utc)
    requests = []

    class Client:
        def __init__(self, model):
            self.model = model

        def latest(self, **request):
            return cycle

        def retrieve(self, **request):
            requests.append({"model": self.model, **request})
            with open(request["target"], "wb") as stream:
                stream.write(b"fixture-grib")

    def decoder(path, *, latitude, longitude, run_issued_at, model_id,
                model_family, stream, product_type):
        rows = []
        if stream == "enfo":
            for parameter in ecmwf.ENSEMBLE_PARAMETERS:
                for member in ecmwf.ENSEMBLE_MEMBERS:
                    rows.append(_value(member, parameter, ecmwf.ENSEMBLE_STEP_HOURS))
        else:
            for parameter in ecmwf.DETERMINISTIC_PARAMETERS:
                for step in ecmwf.DETERMINISTIC_STEPS_HOURS:
                    rows.append(_value("control", parameter, step))
        return rows

    result = asyncio.run(ecmwf.fetch_ecmwf_open_data(
        42.77, -0.36, client_factory=Client, decoder=decoder,
        now=cycle.replace(hour=1),
    ))
    assert result["status"] == "AVAILABLE"
    assert len(result["runs"]) == 3
    assert {run["model_id"] for run in result["runs"]} == {"ifs", "aifs-single"}
    ensemble = next(run for run in result["runs"] if run["stream"] == "enfo")
    assert len(ensemble["values"]) == 150
    assert {row["member_id"] for row in ensemble["values"]} == {str(n) for n in range(1, 51)}
    assert len(requests) == 3
    ensemble_request = next(item for item in requests if item["stream"] == "enfo")
    assert ensemble_request["type"] == "ef"
    assert ensemble_request["number"] == list(range(1, 51))
    assert all(item["date"] == "20261215" and item["time"] == 0 for item in requests)


def test_invalid_coordinates_are_rejected_before_provider_access():
    class NeverClient:
        def __init__(self, model):
            raise AssertionError("provider must not be accessed")

    with pytest.raises(ValueError, match="latitude_out_of_range"):
        asyncio.run(ecmwf.fetch_ecmwf_open_data(91, -0.36, client_factory=NeverClient))
