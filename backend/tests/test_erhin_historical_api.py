import json

from fastapi.testclient import TestClient

from app import erhin_historical_api as api
from app.main import app


def test_endpoint_reports_missing_historical_manifest_as_unavailable():
    response = TestClient(app).get(
        "/api/v1/observations/erhin/historical-coverage?limit=5"
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "UNAVAILABLE"
    assert body["reason"] == "erhin_historical_manifest_missing_or_invalid"
    assert body["entries"] == []
    assert body["known_gaps"]


def test_missing_manifest_reports_unavailable_not_empty_success(monkeypatch, tmp_path):
    monkeypatch.setattr(api, "MANIFEST_PATH", tmp_path / "nope.json")
    out = api.historical_coverage()
    assert out["status"] == "UNAVAILABLE"
    assert out["entries"] == []
    assert out["reason"] == "erhin_historical_manifest_missing_or_invalid"


def test_raw_archive_state_requires_files_not_just_manifest_entries(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "_DATA", tmp_path)
    entries = [
        {"status": "ACQUIRED", "local_path": "raw/erhin/a.zip"},
        {"status": "ACQUIRED", "local_path": "raw/erhin/b.pdf"},
        {"status": "BLOCKED", "local_path": None},
        {"status": "ACQUIRED", "local_path": "../outside.txt"},
    ]
    state = api.raw_archive_state(entries)
    assert state == {
        "status": "MANIFEST_ONLY",
        "expected_files": 3,
        "present_files": 0,
        "missing_files": 3,
        "checksum_revalidated": False,
    }
    target = tmp_path / "raw/erhin/a.zip"
    target.parent.mkdir(parents=True)
    target.write_bytes(b"archive")
    state = api.raw_archive_state(entries)
    assert state["present_files"] == 1
    assert state["missing_files"] == 2
    assert state["status"] == "MANIFEST_ONLY"


def test_default_historical_archive_is_not_claimed_without_committed_evidence():
    assert not api.MANIFEST_PATH.is_file()
    assert not api.COVERAGE_PATH.is_file()
    result = api.historical_coverage(limit=1)
    assert result["status"] == "UNAVAILABLE"
    assert result["entries"] == []
