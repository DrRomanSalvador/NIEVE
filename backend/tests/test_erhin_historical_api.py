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
