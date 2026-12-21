from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import ingestion_scheduler, mvp_production_routes, realtime_situation


def test_manual_ingestion_route_runs_the_full_mvp_cycle(monkeypatch):
    monkeypatch.setenv("INGESTION_ADMIN_TOKEN", "test-admin-token-with-at-least-32-characters")
    calls = []

    async def fake_cycle(*, include_satellite):
        calls.append(include_satellite)
        return {
            "official": {"status": "ONLINE"},
            "continuous": {"status": "ONLINE", "results": [{"source": "weather", "status": "ONLINE"}]},
        }

    monkeypatch.setattr(ingestion_scheduler, "run_mvp_ingestion_cycle", fake_cycle)
    app = FastAPI()
    app.include_router(ingestion_scheduler.router)

    response = TestClient(app).post(
        "/api/ingestion/run",
        headers={"Authorization": "Bearer test-admin-token-with-at-least-32-characters"},
    )

    assert response.status_code == 200, response.text
    assert calls == [True]
    assert response.json()["official"]["status"] == "ONLINE"
    assert response.json()["continuous"]["status"] == "ONLINE"


def test_realtime_refresh_route_runs_full_mvp_cycle(monkeypatch):
    monkeypatch.setenv("INGESTION_ADMIN_TOKEN", "test-admin-token-with-at-least-32-characters")
    calls = []

    async def fake_cycle(*, include_satellite):
        calls.append(include_satellite)
        return {
            "official": {"status": "ONLINE"},
            "continuous": {
                "status": "ONLINE",
                "results": [{"source": "weather", "status": "ONLINE"}],
                "finished_at": "2026-12-17T10:00:00+00:00",
            },
        }

    monkeypatch.setattr(ingestion_scheduler, "run_mvp_ingestion_cycle", fake_cycle)
    monkeypatch.setattr(realtime_situation, "build_realtime_situation", lambda: {"backend": "postgresql"})
    app = FastAPI()
    app.include_router(mvp_production_routes.router)

    response = TestClient(app).post(
        "/api/realtime/refresh",
        headers={"Authorization": "Bearer test-admin-token-with-at-least-32-characters"},
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert calls == [False]
    assert payload["cycle"]["official"]["status"] == "ONLINE"
    assert payload["cycle"]["continuous"]["results"][0]["status"] == "ONLINE"
    assert payload["situation"]["backend"] == "postgresql"



def test_ingestion_authorization_rejects_weak_and_non_bearer_tokens(monkeypatch):
    from app.ingestion_scheduler import _authorized

    for token in ("", "short-token"):
        monkeypatch.setenv("INGESTION_ADMIN_TOKEN", token)
        assert _authorized("Bearer short-token") is False

    token = "test-admin-token-with-at-least-32-characters"
    monkeypatch.setenv("INGESTION_ADMIN_TOKEN", token)
    assert _authorized(token) is False
    assert _authorized(f"Basic {token}") is False
    assert _authorized("Bearer wrong-token") is False
    assert _authorized(f"Bearer {token}") is True
