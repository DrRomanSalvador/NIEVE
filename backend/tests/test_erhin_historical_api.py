import json

from fastapi.testclient import TestClient

from app import erhin_historical_api as api
from app.main import app


def test_endpoint_exposes_coverage_blockers_and_pagination():
    r = TestClient(app).get("/api/v1/observations/erhin/historical-coverage?limit=5")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "OK" and len(body["entries"]) == 5
    assert body["pagination"]["truncated"] is True
    assert body["coverage"]["values_parsed"] is False
    assert any("robots" in g for g in body["known_gaps"])


def test_limit_clamped_and_filters():
    r = TestClient(app).get("/api/v1/observations/erhin/historical-coverage?limit=99999&status=BLOCKED")
    body = r.json()
    assert body["pagination"]["limit"] == api.MAX_LIMIT
    assert body["entries"] and all(e["status"] == "BLOCKED" and e["sha256"] is None for e in body["entries"])


def test_missing_manifest_reports_unavailable_not_empty_success(monkeypatch, tmp_path):
    monkeypatch.setattr(api, "MANIFEST_PATH", tmp_path / "nope.json")
    out = api.historical_coverage()
    assert out["status"] == "UNAVAILABLE" and out["entries"] == []


def test_coverage_counts_match_manifest():
    m = json.loads(api.MANIFEST_PATH.read_text())
    c = json.loads(api.COVERAGE_PATH.read_text())
    acquired = sum(1 for e in m["entries"] if e["status"] == "ACQUIRED")
    assert sum(c["acquired_by_category"].values()) == acquired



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


def test_default_historical_manifest_and_coverage_are_available():
    assert api.MANIFEST_PATH.is_file()
    assert api.COVERAGE_PATH.is_file()
    result = api.historical_coverage(limit=1)
    assert result["status"] == "OK"
    assert result["pagination"]["total"] > 0
    assert result["raw_archive"]["status"] == "MANIFEST_ONLY"
