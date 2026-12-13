import asyncio

import pytest
import app.db as db


class Cursor:
    def __init__(self, one=None, many=None):
        self.one = one
        self.many = many or []
    async def fetchone(self):
        return self.one
    async def fetchall(self):
        return self.many


class FakeConnection:
    def __init__(self, installed=True, available=True, missing=None):
        self.installed = installed
        self.available = available
        self.missing = missing or []
        self.closed = False
    async def execute(self, query, params=None):
        if query == "SELECT 1":
            return Cursor((1,))
        if "pg_extension" in query and "pg_available_extensions" in query:
            return Cursor((self.installed, self.available))
        if "to_regclass" in query:
            return Cursor(many=[(name,) for name in self.missing])
        raise AssertionError(f"Unexpected readiness query: {query}")
    async def close(self):
        self.closed = True


@pytest.mark.parametrize(
    ("installed", "available", "missing", "expected"),
    [
        (False, False, [], "no_postgis_available"),
        (False, True, [], "schema_missing"),
        (True, True, ["piste_prediction"], "schema_missing"),
        (True, True, [], "ready"),
    ],
)
def test_readiness_states_are_explicit_and_read_only(monkeypatch, installed, available, missing, expected):
    connection = FakeConnection(installed, available, missing)
    async def connect(*args, **kwargs):
        return connection
    monkeypatch.setattr(db, "_DATABASE_URL", "postgresql://test.invalid/db")
    monkeypatch.setattr(db.psycopg.AsyncConnection, "connect", connect)
    result = asyncio.run(db.persistence_readiness())
    assert result["status"] == expected
    assert result["last_checked_at"]
    assert "test.invalid" not in str(result)
    assert connection.closed


def test_readiness_not_checked_without_database_url(monkeypatch):
    monkeypatch.setattr(db, "_DATABASE_URL", None)
    result = asyncio.run(db.persistence_readiness())
    assert result["status"] == "not_checked"
    assert result["detail"] == "database_url_not_configured"
    assert result["last_checked_at"]


def test_readiness_connection_error_does_not_expose_exception(monkeypatch):
    async def connect(*args, **kwargs):
        raise RuntimeError("password=do-not-leak")
    monkeypatch.setattr(db, "_DATABASE_URL", "postgresql://secret.invalid/db")
    monkeypatch.setattr(db.psycopg.AsyncConnection, "connect", connect)
    result = asyncio.run(db.persistence_readiness())
    assert result["status"] == "connection_error"
    assert result["detail"] == "database_probe_failed"
    assert "secret" not in str(result)
    assert "do-not-leak" not in str(result)


def test_health_routes_expose_explicit_readiness_without_secrets(monkeypatch):
    from fastapi.testclient import TestClient
    import app.main as main_module
    async def ready():
        return {"status": "schema_missing", "detail": "required_tables_missing",
                "last_checked_at": "2026-12-13T00:00:00+00:00", "missing_tables": ["piste_prediction"]}
    monkeypatch.setattr(main_module, "persistence_readiness", ready)
    client = TestClient(main_module.app)
    for path in ("/api/health", "/health"):
        response = client.get(path)
        assert response.status_code == 200
        persistence = response.json()["persistence"]
        assert persistence["state"] == "schema_missing"
        assert persistence["mode"] == "schema_missing"
        assert persistence["readiness"]["missing_tables"] == ["piste_prediction"]
