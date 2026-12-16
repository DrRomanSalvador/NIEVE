#!/usr/bin/env python3
"""Read-only ECMWF IFS/AIFS three-distinct-cycle live probe."""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import math
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.ecmwf_open_data import ATTRIBUTION, LICENCE_STATUS, SOURCE_ID, SOURCE_URL, decode_grib_nearest, fetch_ecmwf_open_data



def extract_station_point_samples(bundles: list[dict], stations: list[dict], raw_dir: Path) -> dict:
    """Decode the already-downloaded global GRIB bundles at two named ERHIN points.

    Values remain in native ECMWF units and retain step type/range, lead time,
    ensemble member, nearest grid-node coordinates and distance. No interpolation
    or conversion is performed here.
    """
    import numpy as np

    samples = []
    for station in stations:
        for bundle in bundles:
            cycle = datetime.fromisoformat(bundle["run_issued_at_utc"])
            for run in bundle["runs"]:
                raw_path = raw_dir / run["raw_archive_file"]
                if not raw_path.is_file():
                    raise RuntimeError(f"ecmwf_station_raw_file_missing:{raw_path.name}")
                model_family = "IFS" if run["model_id"] == "ifs" else "AIFS"
                rows = decode_grib_nearest(
                    raw_path,
                    latitude=float(station["lat"]),
                    longitude=float(station["lon"]),
                    run_issued_at=cycle,
                    model_id=run["model_id"],
                    model_family=model_family,
                    stream=run["stream"],
                    product_type=run["product_type"],
                )
                if not rows:
                    raise RuntimeError(f"ecmwf_station_point_empty:{station['id']}:{raw_path.name}")
                if run["stream"] == "oper":
                    expected = {(p, step) for p in ("2t", "tp", "sf", "ssrd", "10u", "10v")
                                for step in (6, 12, 24, 48, 72, 96, 120)}
                    found = {(r["parameter"], int(r["step_end_hours"])) for r in rows}
                    if not expected.issubset(found):
                        raise RuntimeError(f"ecmwf_station_deterministic_incomplete:{station['id']}:{run['model_id']}")
                elif run["stream"] == "enfo":
                    expected = {(p, 24, str(member)) for p in ("2t", "tp", "sf") for member in range(1, 51)}
                    found = {(r["parameter"], int(r["step_end_hours"]), str(r["member_id"])) for r in rows}
                    if found != expected:
                        raise RuntimeError(f"ecmwf_station_ensemble_incomplete:{station['id']}")
                else:
                    raise RuntimeError(f"ecmwf_station_stream_unexpected:{run['stream']}")

                record = {
                    "station_id": station["id"],
                    "station_name": station["name"],
                    "station_coordinates": {
                        "latitude": station["lat"],
                        "longitude": station["lon"],
                        "elevation_m": station["elevation_m"],
                        "support": "published ERHIN station point; not a ski-piste measurement",
                    },
                    "run_issued_at_utc": cycle.isoformat(),
                    "cycle_lag_hours": bundle.get("cycle_lag_hours"),
                    "run_age_hours": bundle.get("run_age_hours"),
                    "model_id": run["model_id"],
                    "model_family": model_family,
                    "stream": run["stream"],
                    "product_type": run["product_type"],
                    "raw_archive_file": run["raw_archive_file"],
                    "raw_sha256": run["raw_sha256"],
                    "value_count": len(rows),
                    "member_count": len({r["member_id"] for r in rows}),
                    "grid_support": {
                        "method": "nearest native 0.25 degree grid node; no interpolation",
                        "max_distance_km": max(r["grid_distance_km"] for r in rows),
                        "grid_nodes": sorted({
                            (round(r["grid_latitude"], 5), round(r["grid_longitude"], 5))
                            for r in rows
                        }),
                    },
                    "native_values": rows,
                }
                if run["stream"] == "enfo":
                    quantiles = {}
                    for parameter in ("2t", "tp", "sf"):
                        subset = [r for r in rows if r["parameter"] == parameter and int(r["step_end_hours"]) == 24]
                        if len(subset) != 50:
                            raise RuntimeError(f"ecmwf_ensemble_quantile_member_count_invalid:{station['id']}:{parameter}")
                        values = np.asarray([r["value"] for r in subset], dtype=float)
                        quantiles[parameter] = {
                            "units": subset[0]["units"],
                            "step_type": subset[0]["step_type"],
                            "step_end_hours": 24,
                            "member_count": int(values.size),
                            "p10": float(np.quantile(values, 0.10)),
                            "p50": float(np.quantile(values, 0.50)),
                            "p90": float(np.quantile(values, 0.90)),
                        }
                    record["ensemble_quantiles_at_24h"] = quantiles
                samples.append(record)

    return {
        "status": "ECMWF_STATION_POINT_SAMPLES_DECODED",
        "source_id": SOURCE_ID,
        "source_url": SOURCE_URL,
        "license_status": LICENCE_STATUS,
        "attribution": ATTRIBUTION,
        "dependence_group": "ECMWF",
        "grid_resolution_degrees": 0.25,
        "data_class": "ARCHIVED_NUMERICAL_WEATHER_FORECAST",
        "independent_observation": False,
        "station_count": len(stations),
        "cycle_count": len(bundles),
        "run_bundle_count": len(samples),
        "native_value_count": sum(item["value_count"] for item in samples),
        "stations": [{"station_id": item["id"], "name": item["name"],
                      "latitude": item["lat"], "longitude": item["lon"],
                      "elevation_m": item["elevation_m"]} for item in stations],
        "run_bundles": samples,
        "notice": (
            "Forecast model output only. Values are preserved in native ECMWF units and step semantics; "
            "no observation matching, skill score, calibration or snowpack prediction is implied."
        ),
    }


async def run():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("artifacts/ecmwf-three-cycle-probe.json"))
    parser.add_argument("--raw-dir", type=Path, default=Path("artifacts/raw-grib-three-cycles"))
    args = parser.parse_args()
    bundles = []
    for lag in (0, 6, 24):
        bundle = await fetch_ecmwf_open_data(
            42.77, -0.36, cycle_lag_hours=lag, probe_only=True, raw_archive_dir=args.raw_dir,
        )
        if bundle.get("status") != "AVAILABLE" or bundle.get("persistable") is not False or bundle.get("probe_only") is not True:
            raise RuntimeError(f"ecmwf_three_cycle_bundle_failed:{lag}:{bundle.get('status')}")
        cycle = bundle["run_issued_at_utc"]
        if any(run.get("run_issued_at_utc") != cycle for run in bundle["runs"]):
            raise RuntimeError("ecmwf_three_cycle_mixed_product_cycles")
        summaries = []
        for run in bundle["runs"]:
            values = run["values"]
            if not all(
                isinstance(row.get("value"), (int, float))
                and not isinstance(row.get("value"), bool)
                and math.isfinite(float(row["value"]))
                for row in values
            ):
                raise RuntimeError("ecmwf_three_cycle_non_finite_values")
            raw_name = run.get("raw_archive_file")
            raw_path = args.raw_dir / raw_name if raw_name else None
            if raw_path is None or not raw_path.is_file():
                raise RuntimeError("ecmwf_three_cycle_raw_archive_missing")
            if raw_path.stat().st_size != run["raw_bytes"]:
                raise RuntimeError("ecmwf_three_cycle_raw_archive_size_mismatch")
            hasher = hashlib.sha256()
            with raw_path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    hasher.update(chunk)
            digest = hasher.hexdigest()
            if digest != run["raw_sha256"]:
                raise RuntimeError("ecmwf_three_cycle_raw_archive_sha_mismatch")
            summaries.append({
                "model_id": run["model_id"],
                "stream": run["stream"],
                "product_type": run["product_type"],
                "value_count": len(values),
                "member_count": len({row["member_id"] for row in values}),
                "parameters": sorted({row["parameter"] for row in values}),
                "raw_archive_file": raw_name,
                "raw_bytes": run["raw_bytes"],
                "raw_sha256": run["raw_sha256"],
            })
        bundles.append({
            "cycle_lag_hours": lag,
            "run_issued_at_utc": cycle,
            "latest_cycles_utc": bundle["latest_cycles_utc"],
            "run_age_hours": bundle["run_age_hours"],
            "transport_mirror": bundle["transport_mirror"],
            "runs": summaries,
        })
    station_data = json.loads((ROOT / "data" / "erhin_published_annual_accumulation_2008_2013.json").read_text(encoding="utf-8"))
    stations = [item for item in station_data["stations"] if item["id"] in {"N002", "N004"}]
    if {item["id"] for item in stations} != {"N002", "N004"}:
        raise RuntimeError("ecmwf_station_metadata_missing")
    station_samples = extract_station_point_samples(bundles, stations, args.raw_dir)
    point_output = args.output.with_name("ecmwf-station-point-samples.json")
    point_output.parent.mkdir(parents=True, exist_ok=True)
    point_output.write_text(json.dumps(station_samples, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    cycles = sorted(datetime.fromisoformat(item["run_issued_at_utc"]) for item in bundles)
    distinct = len({item.isoformat() for item in cycles}) == 3
    spacing = [(cycles[i+1]-cycles[i]).total_seconds()/3600 for i in range(2)]
    # The selected runs are intentionally 14 Dec 12Z, 15 Dec 06Z, and 15 Dec 12Z.
    # Chronological gaps are therefore 18h then 6h; compare the gap set so ordering
    # cannot create a false failure while retaining the exact expected intervals.
    if not distinct or sorted(spacing) != [6.0, 18.0]:
        raise RuntimeError(f"ecmwf_three_cycle_spacing_invalid:{spacing}")
    result = {
        "status": "THREE_DISTINCT_CYCLE_BUNDLE_PASS",
        "source_id": SOURCE_ID,
        "source_url": SOURCE_URL,
        "probe_count": len(bundles),
        "distinct_cycle_count": len({item.isoformat() for item in cycles}),
        "cycle_spacing_hours": spacing,
        "bundles": bundles,
        "station_point_sample_file": str(point_output),
        "station_point_count": station_samples["station_count"],
        "station_run_bundle_count": station_samples["run_bundle_count"],
        "station_native_value_count": station_samples["native_value_count"],
        "notice": "Three complete same-cycle IFS/AIFS/50-member IFS-ENS bundles with station-point extraction; technical forecast-source acquisition only, not forecast-skill validation.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": result["status"],
        "distinct_cycle_count": result["distinct_cycle_count"],
        "cycles_utc": [item.isoformat() for item in cycles],
        "cycle_spacing_hours": spacing,
        "total_raw_files": sum(len(item["runs"]) for item in bundles),
        "station_run_bundle_count": station_samples["run_bundle_count"],
        "station_native_value_count": station_samples["native_value_count"],
        "station_point_output": str(point_output),
        "output": str(args.output),
    }, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(run())
