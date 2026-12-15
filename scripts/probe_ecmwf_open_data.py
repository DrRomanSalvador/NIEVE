#!/usr/bin/env python3
"""Three live ECMWF Open Data GRIB2 probes; no persistence or production access."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.ecmwf_open_data import (  # noqa: E402
    SOURCE_ID, SOURCE_URL, _default_client_factory, _utc_datetime,
    decode_grib_nearest,
)

PRODUCTS = (
    {"model_id": "ifs", "model_family": "IFS", "stream": "oper", "product_type": "fc", "number": None},
    {"model_id": "aifs-single", "model_family": "AIFS", "stream": "oper", "product_type": "fc", "number": None},
    {"model_id": "ifs", "model_family": "IFS", "stream": "enfo", "product_type": "ef", "number": 1},
)
MAX_PROBE_BYTES = 64 * 1024 * 1024


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def probe_once(latitude: float, longitude: float, probe_number: int) -> dict:
    clients = [_default_client_factory(product["model_id"]) for product in PRODUCTS]
    latest_requests = (
        {"stream": "oper", "type": "fc", "param": "2t", "step": 24},
        {"stream": "oper", "type": "fc", "param": "2t", "step": 24},
        {"stream": "enfo", "type": "ef", "param": "2t", "step": 24},
    )
    cycles = [
        _utc_datetime(client.latest(**request), "latest_cycle")
        for client, request in zip(clients, latest_requests)
    ]
    if any(cycle.minute != 0 or cycle.hour not in {0, 6, 12, 18} for cycle in cycles):
        raise RuntimeError(f"invalid_provider_cycle:{[x.isoformat() for x in cycles]}")
    cycle = min(cycles)
    age_hours = (datetime.now(timezone.utc) - cycle).total_seconds() / 3600
    if age_hours < -0.25 or age_hours > 15:
        raise RuntimeError(f"stale_or_future_common_cycle:{cycle.isoformat()}:{age_hours:.2f}h")

    results = []
    date_arg, time_arg = cycle.strftime("%Y%m%d"), int(cycle.hour)
    for client, product in zip(clients, PRODUCTS):
        request = {
            "date": date_arg, "time": time_arg,
            "stream": product["stream"], "type": product["product_type"],
            "param": "2t", "step": 24,
        }
        if product["number"] is not None:
            request["number"] = product["number"]
        with tempfile.TemporaryDirectory(prefix="nivo-ecmwf-probe-") as directory:
            target = Path(directory) / "probe.grib2"
            client.retrieve(**request, target=str(target))
            if not target.is_file():
                raise RuntimeError(f"missing_grib:{product['model_id']}:{product['stream']}")
            size = target.stat().st_size
            if size <= 0 or size > MAX_PROBE_BYTES:
                raise RuntimeError(f"probe_size_out_of_bounds:{size}")
            digest = _sha256(target)
            values = decode_grib_nearest(
                target, latitude=latitude, longitude=longitude,
                run_issued_at=cycle, model_id=product["model_id"],
                model_family=product["model_family"], stream=product["stream"],
                product_type=product["product_type"],
            )
            if len(values) != 1:
                raise RuntimeError(f"expected_one_grib_field:{product['model_id']}:{len(values)}")
            value = values[0]
            if value["parameter"] != "2t" or value["step_end_hours"] != 24:
                raise RuntimeError(f"grib_schema_mismatch:{product['model_id']}")
            if value["units"] != "K":
                raise RuntimeError(f"unexpected_temperature_unit:{value['units']}")
            if product["number"] is not None and value["member_id"] != str(product["number"]):
                raise RuntimeError(f"ensemble_member_mismatch:{value['member_id']}")
            results.append({
                "model_id": product["model_id"], "stream": product["stream"],
                "product_type": product["product_type"], "member_id": value["member_id"],
                "parameter": value["parameter"], "units": value["units"],
                "value": value["value"], "grid_latitude": value["grid_latitude"],
                "grid_longitude": value["grid_longitude"],
                "grid_distance_km": value["grid_distance_km"],
                "raw_bytes": size, "raw_sha256": digest,
            })
    return {
        "probe": probe_number, "source_id": SOURCE_ID, "source_url": SOURCE_URL,
        "run_issued_at_utc": cycle.isoformat(),
        "latest_cycles_utc": [item.isoformat() for item in cycles],
        "run_age_hours": age_hours, "products": results,
        "status": "PASS",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--probes", type=int, default=3)
    parser.add_argument("--latitude", type=float, default=42.77)
    parser.add_argument("--longitude", type=float, default=-0.36)
    parser.add_argument("--output", type=Path, default=Path("artifacts/ecmwf-live-probes.json"))
    args = parser.parse_args()
    if args.probes != 3:
        parser.error("--probes must be exactly 3 for the B2 stability gate")
    if not -90 <= args.latitude <= 90 or not -180 <= args.longitude <= 180:
        parser.error("coordinates out of range")
    results = []
    for index in range(1, args.probes + 1):
        results.append(probe_once(args.latitude, args.longitude, index))
        if index != args.probes:
            time.sleep(2)
    if len(results) != 3 or any(item["status"] != "PASS" for item in results):
        raise SystemExit("ECMWF_THREE_PROBE_GATE_FAILED")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps({
        "status": "THREE_STABLE_PROBES_PASS",
        "source_id": SOURCE_ID,
        "probes": results,
        "distinct_cycles": sorted({item["run_issued_at_utc"] for item in results}),
        "interpretation": "Three successful live downloads and GRIB schema checks; not forecast-skill validation.",
    }, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "THREE_STABLE_PROBES_PASS", "output": str(args.output),
                      "cycles": [item["run_issued_at_utc"] for item in results]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
