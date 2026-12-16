import importlib.util
from datetime import datetime, timezone
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "probe_ecmwf_three_cycles.py"
SPEC = importlib.util.spec_from_file_location("ecmwf_three_cycle_probe", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def test_ecmwf_station_extraction_preserves_native_fields_and_ensemble_quantiles(tmp_path, monkeypatch):
    runs = [
        {"model_id": "ifs", "stream": "oper", "product_type": "fc", "raw_archive_file": "ifs.grib2", "raw_sha256": "a" * 64},
        {"model_id": "aifs-single", "stream": "oper", "product_type": "fc", "raw_archive_file": "aifs.grib2", "raw_sha256": "b" * 64},
        {"model_id": "ifs", "stream": "enfo", "product_type": "pf", "raw_archive_file": "enfo.grib2", "raw_sha256": "c" * 64},
    ]
    for run in runs:
        (tmp_path / run["raw_archive_file"]).write_bytes(b"fixture")

    def fake_decode(path, *, latitude, longitude, run_issued_at, model_id,
                    model_family, stream, product_type):
        rows = []
        if stream == "oper":
            for parameter in ("2t", "tp", "sf", "ssrd", "10u", "10v"):
                for step in (6, 12, 24, 48, 72, 96, 120):
                    rows.append({
                        "member_id": "control", "parameter": parameter,
                        "step_end_hours": step, "value": float(step),
                        "units": "native", "step_type": "accum" if parameter in {"tp", "sf", "ssrd"} else "instant",
                        "grid_latitude": latitude, "grid_longitude": longitude,
                        "grid_distance_km": 2.0,
                    })
        else:
            for parameter in ("2t", "tp", "sf"):
                for member in range(1, 51):
                    rows.append({
                        "member_id": str(member), "parameter": parameter,
                        "step_end_hours": 24, "value": float(member),
                        "units": "native", "step_type": "accum" if parameter in {"tp", "sf"} else "instant",
                        "grid_latitude": latitude, "grid_longitude": longitude,
                        "grid_distance_km": 3.0,
                    })
        return rows

    monkeypatch.setattr(MODULE, "decode_grib_nearest", fake_decode)
    bundles = [{
        "run_issued_at_utc": "2026-12-15T12:00:00+00:00",
        "runs": runs,
    }]
    stations = [
        {"id": "N002", "name": "Izas", "lat": 42.75, "lon": -0.43, "elevation_m": 2080},
        {"id": "N004", "name": "Bachimaña", "lat": 42.79, "lon": -0.22, "elevation_m": 2220},
    ]
    result = MODULE.extract_station_point_samples(bundles, stations, tmp_path)
    assert result["status"] == "ECMWF_STATION_POINT_SAMPLES_DECODED"
    assert result["independent_observation"] is False
    assert result["station_count"] == 2
    assert result["run_bundle_count"] == 6
    assert result["native_value_count"] == 468
    ensemble = next(item for item in result["run_bundles"] if item["station_id"] == "N002" and item["stream"] == "enfo")
    assert ensemble["member_count"] == 50
    assert ensemble["ensemble_quantiles_at_24h"]["sf"]["member_count"] == 50
    assert ensemble["ensemble_quantiles_at_24h"]["sf"]["p50"] == 25.5
    deterministic = next(item for item in result["run_bundles"] if item["station_id"] == "N004" and item["stream"] == "oper")
    assert deterministic["native_values"][0]["units"] == "native"
    assert deterministic["native_values"][0]["step_type"] in {"instant", "accum"}
    assert deterministic["grid_support"]["method"].startswith("nearest native")
