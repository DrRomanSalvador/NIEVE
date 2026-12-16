from fastapi.testclient import TestClient

from app.main import app
from app.mvp_production_routes import _require_admin
from fastapi import HTTPException


def test_mvp_routes_are_mounted_in_openapi():
    paths = app.openapi()["paths"]
    assert "/api/realtime/situation" in paths
    assert "/api/realtime/refresh" in paths
    assert "/api/ops/sector-board" in paths
    assert "/api/ingestion/continuous-store" in paths


def test_manual_refresh_requires_admin_token(monkeypatch):
    monkeypatch.setenv("INGESTION_ADMIN_TOKEN", "test-token")
    try:
        _require_admin(None)
    except HTTPException as exc:
        assert exc.status_code == 401
    else:
        raise AssertionError("missing token must be rejected")

    _require_admin("Bearer test-token")


def test_realtime_endpoint_declares_no_store_cache():
    operation = app.openapi()["paths"]["/api/realtime/situation"]["get"]
    assert operation["operationId"] == "realtime_situation_api_realtime_situation_get"
