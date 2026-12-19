import asyncio
import copy
import os
from datetime import datetime, timedelta, timezone

import pytest

from app.db import persist_nwp_forecast_bundle
from app.ecmwf_open_data import (
    ATTRIBUTION, LICENCE_STATUS, MIRROR_SOURCE, SOURCE_ID, SOURCE_URL,
    DETERMINISTIC_PARAMETERS, DETERMINISTIC_STEPS_HOURS, AIFS_DETERMINISTIC_STEPS_HOURS,
    ENSEMBLE_PARAMETERS, ENSEMBLE_MEMBERS, ENSEMBLE_STEP_HOURS,
)


@pytest.mark.integration
@pytest.mark.skipif(os.getenv("MIGRATION_TEST_POSTGIS") != "1",
                    reason="requires isolated PostGIS integration database with init.sql applied")
def test_ecmwf_forecast_persistence_is_append_only_and_idempotent():
    cycle = datetime(2026, 12, 15, 0, tzinfo=timezone.utc)
    runs = []
    products = (
        ("ifs", "IFS", "oper", "fc"),
        ("aifs-single", "AIFS", "oper", "fc"),
        ("ifs", "IFS", "enfo", "pf"),
    )
    for model, family, stream, product_type in products:
        if stream == "enfo":
            members = [
                (member, parameter, ENSEMBLE_STEP_HOURS)
                for parameter in ENSEMBLE_PARAMETERS for member in ENSEMBLE_MEMBERS
            ]
        else:
            members = [
                ("control", parameter, step)
                for parameter in DETERMINISTIC_PARAMETERS
                for step in (AIFS_DETERMINISTIC_STEPS_HOURS if model == "aifs-single" else DETERMINISTIC_STEPS_HOURS)
            ]
        values = []
        for member, parameter, step in members:
            values.append({
                "member_id": str(member), "parameter": parameter,
                "step_start_hours": 0, "step_end_hours": step,
                "step_range": f"0-{step}",
                "valid_at_utc": (cycle + timedelta(hours=step)).isoformat(),
                "value": 273.15, "units": "K",
                "grid_latitude": 42.75, "grid_longitude": -0.25,
                "grid_distance_km": 4.0,
                "spatial_support": "NEAREST_ECMWF_0P25_GRID_NODE_NO_INTERPOLATION",
                "level_type": "surface",
            })
        runs.append({
            "source_id": SOURCE_ID, "model_id": model, "model_family": family,
            "stream": stream, "product_type": product_type,
            "dependence_group": "ECMWF", "transport_mirror": MIRROR_SOURCE,
            "run_issued_at_utc": cycle.isoformat(),
            "retrieved_at_utc": (cycle + timedelta(hours=1)).isoformat(),
            "grid_resolution_degrees": 0.25, "source_url": SOURCE_URL,
            "raw_sha256": (("b" if model == "ifs" and stream == "enfo" else "c" if model == "aifs-single" else "a") * 64),
            "raw_bytes": 100, "license_status": LICENCE_STATUS,
            "attribution": ATTRIBUTION, "values": values,
        })
    bundle = {
        "status": "AVAILABLE", "persistable": True, "source_id": SOURCE_ID,
        "coordinates": {"latitude": 42.77, "longitude": -0.36}, "transport_mirror": MIRROR_SOURCE,
        "run_issued_at_utc": cycle.isoformat(), "runs": runs,
    }

    first = asyncio.run(persist_nwp_forecast_bundle(bundle))
    replay = copy.deepcopy(bundle)
    replay["transport_mirror"] = "aws"
    for run in replay["runs"]:
        run["transport_mirror"] = "aws"
        run["retrieved_at_utc"] = (cycle + timedelta(hours=2)).isoformat()
    second = asyncio.run(persist_nwp_forecast_bundle(replay))
    assert first["persisted"] is True
    assert second["persisted"] is True
    assert first["runs"] == second["runs"] == 3
    assert first["values"] == second["values"] == 558
    assert [item["run_id"] for item in first["model_runs"]] == [
        item["run_id"] for item in second["model_runs"]
    ]

    # A repeated content key must not silently accept a changed decoded value.
    changed = copy.deepcopy(bundle)
    changed["runs"][0]["values"][0]["value"] = 274.15
    rejected = asyncio.run(persist_nwp_forecast_bundle(changed))
    assert rejected["persisted"] is False
    assert rejected["status"] == "PERSISTENCE_FAILED"

    # The failed conflicting transaction must leave the original immutable rows intact.
    after_rejection = asyncio.run(persist_nwp_forecast_bundle(bundle))
    assert after_rejection["persisted"] is True
    assert after_rejection["runs"] == 3
    assert after_rejection["values"] == 234
