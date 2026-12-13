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
        self.statements = []
    async def execute(self, query, params=None):
        self.statements.append(query)
        if query.startswith("BEGIN READ ONLY") or query.startswith("SET LOCAL"):
            return Cursor()
        if query == "SELECT 1":
            return Cursor((1,))
        if "pg_extension" in query and "pg_available_extensions" in query:
            return Cursor((self.installed, self.available, "3.7.0" if self.installed else None))
        if "to_regclass" in query:
            return Cursor(many=[(name,) for name in self.missing])
        raise AssertionError(f"Unexpected readiness query: {query}")
    async def close(self):
        self.closed = True


@pytest.mark.parametrize(
    ("installed", "available", "missing", "expected"),
    [
        (False, False, [], "no_postgis_available"),
        (True, False, [], "no_postgis_available"),
        (False, True, [], "postgis_not_enabled"),
        (True, True, ["piste_prediction"], "schema_missing"),
        (True, True, [], "ready"),
    ],
)
def test_readiness_states_are_explicit_and_read_only(monkeypatch, installed, available, missing, expected):
    connection = FakeConnection(installed, available, missing)
    async def connect(*args, **kwargs):
        return connection
    monkeypatch.setattr(db, "_DATABASE_URL", "postgresql://test.invalid/db")
    db._READINESS_CACHE.clear()
    monkeypatch.setattr(db.psycopg.AsyncConnection, "connect", connect)
    result = asyncio.run(db.persistence_readiness())
    assert result["status"] == expected
    assert result["last_checked_at"]
    assert "test.invalid" not in str(result)
    assert connection.closed
    assert connection.statements[0] == "BEGIN READ ONLY"
    assert connection.statements[1].startswith("SET LOCAL statement_timeout")
    assert all(q == "SELECT 1" or q.startswith("SELECT ") or q == "BEGIN READ ONLY" or q.startswith("SET LOCAL") for q in connection.statements)
    if expected == "ready":
        assert result["postgis_version"] == "3.7.0"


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
    db._READINESS_CACHE.clear()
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
        return {"status": "schema_missing", "state": "schema_missing", "mode": "schema_missing",
                "schema_ready": False, "auto_init": True, "postgis_version": "3.7.0",
                "detail": "required_tables_missing", "last_checked_at": "2026-12-13T00:00:00+00:00",
                "missing_tables": ["piste_prediction"]}
    monkeypatch.setattr(main_module, "persistence_readiness", ready)
    client = TestClient(main_module.app)
    for path in ("/api/health", "/health"):
        response = client.get(path)
        assert response.status_code == 200
        persistence = response.json()["persistence"]
        assert persistence["state"] == "schema_missing"
        assert persistence["schema_ready"] is False
        assert persistence["readiness"]["missing_tables"] == ["piste_prediction"]




def test_health_schema_ready_uses_readiness_not_stale_init_flag(monkeypatch):
    from fastapi.testclient import TestClient
    import app.main as main_module
    monkeypatch.setattr(db, "_SCHEMA_READY", False)
    async def ready():
        return {"status": "ready", "state": "ready", "mode": "ready", "schema_ready": True,
                "auto_init": True, "detail": "postgres_postgis_schema_ready",
                "last_checked_at": "2026-12-13T19:52:21+00:00", "missing_tables": [],
                "postgis_version": "3.7.0"}
    monkeypatch.setattr(main_module, "persistence_readiness", ready)
    response = TestClient(main_module.app).get("/api/health")
    assert response.status_code == 200
    persistence = response.json()["persistence"]
    assert persistence["readiness"]["status"] == "ready"
    assert persistence["schema_ready"] is True

def test_readiness_connection_error_is_explicit(monkeypatch):
    async def connect(*args, **kwargs):
        raise OSError("database unavailable")
    monkeypatch.setattr(db, "_DATABASE_URL", "postgresql://down.invalid/db")
    db._READINESS_CACHE.clear()
    monkeypatch.setattr(db.psycopg.AsyncConnection, "connect", connect)
    result = asyncio.run(db.persistence_readiness())
    assert result["status"] == "connection_error"
    assert result["postgis_version"] is None


def test_ready_route_returns_503_until_persistence_is_ready(monkeypatch):
    from fastapi.testclient import TestClient
    import app.main as main_module
    async def missing():
        return {"status": "schema_missing", "state": "schema_missing", "mode": "schema_missing",
                "schema_ready": False, "auto_init": True, "detail": "required_tables_missing",
                "last_checked_at": "2026-12-13T00:00:00+00:00", "missing_tables": ["weather_snapshot"],
                "postgis_version": "3.7.0"}
    monkeypatch.setattr(main_module, "persistence_readiness", missing)
    response = TestClient(main_module.app).get("/ready")
    assert response.status_code == 503
    assert response.json()["detail"]["persistence"]["status"] == "schema_missing"


def test_ready_route_returns_200_when_persistence_is_ready(monkeypatch):
    from fastapi.testclient import TestClient
    import app.main as main_module
    async def ready():
        return {"status": "ready", "state": "ready", "mode": "ready", "schema_ready": True,
                "auto_init": True, "detail": "postgres_postgis_schema_ready",
                "last_checked_at": "2026-12-13T00:00:00+00:00", "missing_tables": [],
                "postgis_version": "3.7.0"}
    monkeypatch.setattr(main_module, "persistence_readiness", ready)
    response = TestClient(main_module.app).get("/ready")
    assert response.status_code == 200
    assert response.json()["persistence"]["status"] == "ready"



def test_auto_init_false_never_runs_initialization_when_schema_missing(monkeypatch):
    monkeypatch.setattr(db, "_PERSISTENCE_AUTO_INIT", False)
    monkeypatch.setattr(db, "_DATABASE_URL", "postgresql://readonly.invalid/db")
    monkeypatch.setattr(db, "_SCHEMA_READY", False)
    monkeypatch.setattr(db, "_RETRY_AFTER", 9999999999.0)
    async def missing():
        return {"status": "schema_missing", "state": "schema_missing", "mode": "schema_missing",
                "schema_ready": False, "auto_init": False, "detail": "required_tables_missing",
                "last_checked_at": "2026-12-13T00:00:00+00:00", "missing_tables": ["weather_snapshot"],
                "postgis_version": "3.7.0"}
    async def forbidden_connect(*args, **kwargs):
        raise AssertionError("connection must not be opened for a schema-missing database")
    monkeypatch.setattr(db, "persistence_readiness", missing)
    monkeypatch.setattr(db.psycopg.AsyncConnection, "connect", forbidden_connect)
    result = asyncio.run(db._initialize_locked())
    assert result is False
    assert db._STATE == "schema_missing"
    assert db._LAST_ERROR == "schema_missing; migración pendiente"


def test_health_exposes_auto_init_and_readiness_mode(monkeypatch):
    from fastapi.testclient import TestClient
    import app.main as main_module
    monkeypatch.setattr(db, "_PERSISTENCE_AUTO_INIT", False)
    async def missing():
        return {"status": "schema_missing", "state": "schema_missing", "mode": "schema_missing",
                "schema_ready": False, "auto_init": False,
                "detail": "required_tables_missing",
                "last_checked_at": "2026-12-13T00:00:00+00:00",
                "missing_tables": ["weather_snapshot"], "postgis_version": "3.7.0"}
    monkeypatch.setattr(main_module, "persistence_readiness", missing)
    response = TestClient(main_module.app).get("/health")
    assert response.status_code == 200
    persistence = response.json()["persistence"]
    assert persistence["auto_init"] is False
    assert persistence["mode"] == "schema_missing"


def test_weather_route_fails_closed_with_explicit_schema_detail(monkeypatch):
    from fastapi import HTTPException
    import app.main as main_module
    async def weather(*args, **kwargs):
        return {"data": [], "metadata": {}}
    async def persist(*args, **kwargs):
        raise RuntimeError("schema_missing; migración pendiente")
    monkeypatch.setattr(main_module, "forecast_bundle", weather)
    monkeypatch.setattr(main_module, "persist_weather_snapshot", persist)
    with pytest.raises(HTTPException) as exc:
        asyncio.run(main_module._weather_uncached("formigal", "open_meteo"))
    assert exc.value.status_code == 503
    assert exc.value.detail == "schema_missing; migración pendiente"


@pytest.mark.parametrize(
    ("status", "missing", "version"),
    [
        ("not_checked", [], None), ("ready", [], "3.7.0"),
        ("no_postgis_available", [], None), ("postgis_not_enabled", [], None),
        ("schema_missing", ["piste"], "3.7.0"), ("connection_error", [], None),
    ],
)
def test_health_and_ready_truth_table(monkeypatch, status, missing, version):
    from fastapi.testclient import TestClient
    import app.main as main_module
    allowed = {"not_checked", "ready", "no_postgis_available", "postgis_not_enabled",
               "schema_missing", "connection_error"}
    assert status in allowed
    mode = "waiting_for_postgis" if status == "not_checked" else status
    canonical = {
        "status": status, "state": status, "mode": mode,
        "schema_ready": status == "ready", "missing_tables": missing,
        "postgis_version": version, "auto_init": False,
        "detail": "fixture", "last_checked_at": "2026-12-13T20:00:00+00:00",
    }
    async def probe():
        return canonical
    monkeypatch.setattr(main_module, "persistence_readiness", probe)
    monkeypatch.setattr(db, "_LAST_READINESS_RESULT", canonical)
    client = TestClient(main_module.app)
    for path in ("/health", "/api/health"):
        response = client.get(path)
        assert response.status_code == 200
        persistence = response.json()["persistence"]
        assert persistence["state"] == status
        assert persistence["mode"] == mode
        assert persistence["schema_ready"] is (status == "ready")
        assert persistence["missing_tables"] == missing
        assert persistence["postgis_version"] == version
        assert persistence["auto_init"] is False
        assert persistence["readiness"]["status"] == status
    response = client.get("/ready")
    assert response.status_code == (200 if status == "ready" else 503)
    if status == "ready":
        assert response.json()["status"] == "ready"
        assert response.json()["persistence"]["schema_ready"] is True
        assert response.json()["persistence"]["missing_tables"] == []
    else:
        assert response.json()["detail"]["persistence"]["state"] == status


def test_readiness_openapi_retains_and_deprecates_legacy_fields():
    from fastapi.testclient import TestClient
    import app.main as main_module
    schema = TestClient(main_module.app).get("/openapi.json").json()
    persistence = schema["components"]["schemas"]["PersistenceHealth"]["allOf"][1]["properties"]
    for field in ("enabled", "last_error", "memory_observation_count"):
        assert persistence[field]["deprecated"] is True
    canonical = schema["components"]["schemas"]["PersistenceReadiness"]["properties"]
    assert set(canonical["state"]["enum"]) == {
        "not_checked", "ready", "no_postgis_available", "postgis_not_enabled",
        "schema_missing", "connection_error",
    }
