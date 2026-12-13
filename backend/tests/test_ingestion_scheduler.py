from datetime import datetime, timezone

import pytest

from app import ingestion_scheduler as scheduler


def test_fingerprint_is_canonical_and_stable():
    assert scheduler._fingerprint({"b": 2, "a": 1}) == scheduler._fingerprint({"a": 1, "b": 2})


def test_status_retains_last_valid_product_when_provider_degrades(monkeypatch):
    scheduler._state.clear()
    scheduler._set_status("sentinel-2-l2a", status="ONLINE", product_id="S2A_TEST",
                          observed_at="2026-12-13T10:00:00Z",
                          fetched_at="2026-12-13T10:05:00+00:00", digest="a" * 64)
    scheduler._set_status("sentinel-2-l2a", status="DEGRADED", error="TimeoutError")
    current = scheduler._snapshot_status()["sentinel-2-l2a"]
    assert current["product_id"] == "S2A_TEST"
    assert current["payload_sha256"] == "a" * 64
    assert current["last_success_at"] == "2026-12-13T10:05:00+00:00"
    assert current["observed_at"] == "2026-12-13T10:00:00Z"
    assert current["status"] == "DEGRADED"


@pytest.mark.asyncio
async def test_aemet_without_key_is_unconfigured_not_failure(monkeypatch):
    monkeypatch.delenv("AEMET_API_KEY", raising=False)
    scheduler._state.clear()
    result = await scheduler.ingest_aemet()
    assert result == {"status": "UNCONFIGURED", "detail": "UNCONFIGURED_API_KEY"}
    assert scheduler._snapshot_status()["aemet"]["status"] == "UNCONFIGURED"


@pytest.mark.asyncio
async def test_saih_without_verified_feed_is_unconfigured(monkeypatch):
    monkeypatch.delenv("SAIH_EBRO_FEED_URL", raising=False)
    monkeypatch.setattr(scheduler, "SAIH_URL", None)
    scheduler._state.clear()
    result = await scheduler.ingest_saih()
    assert result["status"] == "UNCONFIGURED"
    assert "not guessed" in result["detail"]


@pytest.mark.asyncio
async def test_copernicus_no_scene_is_not_a_provider_failure(monkeypatch):
    class Response:
        def raise_for_status(self): pass
        def json(self): return {"features": []}

    class Client:
        def __init__(self, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def post(self, *args, **kwargs): return Response()

    monkeypatch.setattr(scheduler.httpx, "AsyncClient", Client)
    scheduler._state.clear()
    result = await scheduler.discover_copernicus("sentinel-2-l2a")
    assert result == {"status": "NO_NEW_SCENE", "items": 0}
    assert scheduler._snapshot_status()["sentinel-2-l2a"]["status"] == "NO_NEW_SCENE"


def test_status_endpoint_exposes_intervals_and_configuration(monkeypatch):
    from fastapi.testclient import TestClient
    from fastapi import FastAPI

    app = FastAPI()
    app.include_router(scheduler.router)
    monkeypatch.setenv("INGESTION_SCHEDULER_ENABLED", "true")
    monkeypatch.delenv("AEMET_API_KEY", raising=False)
    monkeypatch.delenv("SAIH_EBRO_FEED_URL", raising=False)
    response = TestClient(app).get("/api/ingestion/status")
    assert response.status_code == 200
    payload = response.json()
    assert payload["interval_seconds"]["weather"] == 10800
    assert payload["interval_seconds"]["satellite"] == 172800
    assert payload["aemet_api_key_configured"] is False
    assert payload["saih_feed_configured"] is False
