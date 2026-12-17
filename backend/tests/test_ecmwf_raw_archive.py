from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from app.ecmwf_open_data import _retrieve_product


class _FakeClient:
    def retrieve(self, **kwargs):
        Path(kwargs["target"]).write_bytes(b"GRIB2-test-payload")


def _decoder(_path, **kwargs):
    return [{
        "member_id": "control",
        "parameter": "2t",
        "step_start_hours": 0,
        "step_end_hours": 6,
        "step_range": "0-6",
        "valid_at_utc": "2026-12-17T06:00:00+00:00",
        "value": 268.15,
        "units": "K",
        "grid_latitude": 42.75,
        "grid_longitude": -0.25,
        "grid_distance_km": 1.0,
        "spatial_support": "NEAREST_ECMWF_0P25_GRID_NODE_NO_INTERPOLATION",
        "level_type": "heightAboveGround",
    }]


def test_retrieve_product_archives_grib_and_atomic_manifest(tmp_path):
    model = {
        "model_id": "ifs",
        "model_family": "IFS",
        "stream": "oper",
        "product_type": "fc",
    }
    cycle = datetime(2026, 12, 17, 0, tzinfo=timezone.utc)

    run = _retrieve_product(
        _FakeClient(),
        request={"date": "20261217"},
        model=model,
        cycle=cycle,
        latitude=42.77,
        longitude=-0.36,
        decoder=_decoder,
        raw_archive_dir=tmp_path,
    )

    archived = tmp_path / run["raw_archive_file"]
    manifest_path = archived.with_suffix(archived.suffix + ".json")
    assert archived.is_file()
    assert manifest_path.is_file()
    assert archived.stat().st_size == run["raw_bytes"]
    assert hashlib.sha256(archived.read_bytes()).hexdigest() == run["raw_sha256"]

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["sha256"] == run["raw_sha256"]
    assert manifest["bytes"] == run["raw_bytes"]
    assert manifest["file"] == archived.name
    assert manifest["run_issued_at_utc"] == cycle.isoformat()


def test_retrieve_product_without_archive_target_does_not_claim_archive(tmp_path):
    model = {
        "model_id": "ifs",
        "model_family": "IFS",
        "stream": "oper",
        "product_type": "fc",
    }
    run = _retrieve_product(
        _FakeClient(),
        request={"date": "20261217"},
        model=model,
        cycle=datetime(2026, 12, 17, 0, tzinfo=timezone.utc),
        latitude=42.77,
        longitude=-0.36,
        decoder=_decoder,
        raw_archive_dir=None,
    )
    assert run["raw_archive_file"] is None
    assert list(tmp_path.iterdir()) == []


def test_scheduler_refuses_ecmwf_download_without_verified_volume_mount(monkeypatch, tmp_path):
    import asyncio
    from app import ingestion_scheduler as scheduler

    monkeypatch.setenv("ECMWF_OPEN_DATA_ENABLED", "true")
    monkeypatch.setenv("ECMWF_RAW_ARCHIVE_MOUNT", str(tmp_path))
    monkeypatch.setenv("ECMWF_RAW_ARCHIVE_DIR", str(tmp_path / "ecmwf" / "raw"))
    monkeypatch.setattr(scheduler.Path, "is_mount", lambda self: False)

    status_updates = []
    monkeypatch.setattr(
        scheduler, "_set_status",
        lambda name, **kwargs: status_updates.append((name, kwargs)),
    )

    async def forbidden_download(*args, **kwargs):
        raise AssertionError("ECMWF download must not run without a verified volume")

    monkeypatch.setattr(scheduler, "fetch_ecmwf_open_data", forbidden_download)
    result = asyncio.run(scheduler.ingest_ecmwf())

    assert result["status"] == "UNAVAILABLE"
    assert result["persisted"] is False
    assert result["detail"] == "ECMWF_RAW_ARCHIVE_MOUNT_NOT_VERIFIED"
    assert status_updates[-1][1]["status"] == "UNAVAILABLE"
