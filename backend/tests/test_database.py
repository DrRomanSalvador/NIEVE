import asyncio
import os
from pathlib import Path

from fastapi.testclient import TestClient

os.environ.setdefault(
    "FRONTEND_DIR",
    str(Path(__file__).resolve().parents[2] / "frontend"),
)

from app import db, main


def _reset_database_state(monkeypatch):
    monkeypatch.setattr(db, "_DATABASE_URL", "postgresql://test.invalid/test")
    monkeypatch.setattr(db, "_CONNECTION", None)
    monkeypatch.setattr(db, "_SCHEMA_READY", False)
    monkeypatch.setattr(db, "_STATE", "waiting_for_postgis")
    monkeypatch.setattr(db, "_LAST_ERROR", None)
    monkeypatch.setattr(db, "_LAST_CHECKED_AT", None)
    monkeypatch.setattr(db, "_RETRY_AFTER", 0.0)
    monkeypatch.setattr(db, "_LOCK", asyncio.Lock())


def test_prediction_api_degrades_to_memory_when_postgres_connection_fails(monkeypatch):
    _reset_database_state(monkeypatch)
    connect_arguments = {}

    async def fail_connect(_dsn, **kwargs):
        connect_arguments.update(kwargs)
        raise OSError("simulated PostgreSQL outage")

    async def fake_weather(_resort, _mode):
        return {"data": [], "metadata": {
            "source": "synthetic_demo", "data_type": "synthetic_estimate",
            "fetched_at": "2026-12-13T10:00:00+00:00", "synthetic": True,
        }}

    async def fake_snow_report():
        return {"status": "source_unavailable", "observations": {}}

    async def fake_result(_piste, _weather, _snow_observation=None):
        return {"test_result": "computed_in_memory"}

    monkeypatch.setattr(db.psycopg.AsyncConnection, "connect", fail_connect)
    monkeypatch.setattr(main, "_weather", fake_weather)
    monkeypatch.setattr(main, "_snow_report_safe", fake_snow_report)
    monkeypatch.setattr(main, "_result", fake_result)

    response = TestClient(main.app).get("/api/predictions/for-001?mode=demo")

    assert response.status_code == 200
    assert response.json()["result"]["test_result"] == "computed_in_memory"
    assert connect_arguments["connect_timeout"] == 1.0
    status = db.persistence_status()
    assert status["state"] == "degraded"
    assert "OSError" in status["last_error"]
    assert status["last_checked_at"] is not None


def test_persistence_timeout_degrades_without_raising(monkeypatch):
    _reset_database_state(monkeypatch)

    async def slow_initialization():
        await asyncio.sleep(2.0)
        return True

    monkeypatch.setattr(db, "_initialize_locked", slow_initialization)

    result = asyncio.run(db.persist_predictions([], "demo"))

    assert result is False
    status = db.persistence_status()
    assert status["state"] == "degraded"
    assert "TimeoutError" in status["last_error"]
    assert status["last_checked_at"] is not None


def test_success_clears_previous_database_error(monkeypatch):
    _reset_database_state(monkeypatch)
    monkeypatch.setattr(db, "_LAST_ERROR", "OSError: previous outage")

    db._record_success()

    status = db.persistence_status()
    assert status["last_error"] is None
    assert status["last_checked_at"] is not None
