"""Versioned migration safety and production-simulation tests."""
from __future__ import annotations

import asyncio
import importlib.util
import os
import uuid
from pathlib import Path

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo

from app import migrate

ROOT = Path(__file__).resolve().parents[2]
LEGACY_TABLES = (
    "resort", "piste", "forecast_run", "piste_prediction",
    "normalized_observation", "spatial_ref_sys",
)


def test_dry_run_prints_additive_plan_without_connecting(monkeypatch, capsys):
    def forbidden(*args, **kwargs):
        raise AssertionError("dry-run must not connect")
    monkeypatch.setattr(migrate.psycopg, "connect", forbidden)
    assert migrate.main(["--dry-run"]) == 0
    output = capsys.readouterr().out
    assert "CREATE TABLE IF NOT EXISTS schema_migrations" in output
    assert "CREATE TABLE IF NOT EXISTS weather_snapshot" in output
    assert "CREATE TABLE IF NOT EXISTS weather_snapshot_hourly" in output
    assert "CREATE TABLE IF NOT EXISTS weather_snapshot_capture" in output
    assert "CREATE TABLE IF NOT EXISTS nwp_forecast_run" in output
    assert "CREATE TABLE IF NOT EXISTS nwp_forecast_value" in output
    assert "CREATE TABLE IF NOT EXISTS continuous_feed_snapshots" in output
    assert "CREATE TABLE IF NOT EXISTS stratospheric_forecast_run" in output
    assert "CREATE TABLE IF NOT EXISTS stratospheric_forecast_value" in output
    assert "CREATE TABLE IF NOT EXISTS stratospheric_forecast_run" in output
    assert "CREATE TABLE IF NOT EXISTS stratospheric_forecast_value" in output
    assert "CREATE TABLE IF NOT EXISTS forecast_run_provenance" in output


def test_migration_discovery_includes_legacy_and_calendar_versioned_files():
    assert [path.name for path in migrate.migration_files()] == [
        "0001_weather_snapshot_tables.sql",
        "20261215_001_nwp_forecasts.sql",
        "20261217_001_continuous_feed_snapshots.sql",
        "20261217_002_erhin_historical_provenance.sql",
        "20261221_003_forecast_run_provenance.sql",
        "20261224_004_stratospheric_forecasts.sql",
        "20261224_004_stratospheric_forecasts.sql",
    ]


def test_apply_requires_explicit_confirmation_before_connecting(monkeypatch, capsys):
    monkeypatch.delenv("MIGRATE_CONFIRM", raising=False)
    def forbidden(*args, **kwargs):
        raise AssertionError("apply must refuse before connecting")
    monkeypatch.setattr(migrate.psycopg, "connect", forbidden)
    assert migrate.main(["apply"]) == 2
    assert "I_HAVE_A_BACKUP" in capsys.readouterr().err


def test_migration_sql_linter_rejects_destructive_constructs():
    path = ROOT / "scripts" / "lint_migrations.py"
    spec = importlib.util.spec_from_file_location("lint_migrations", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    assert module.lint_sql_text("DROP TABLE piste;", "bad.sql")
    assert module.lint_sql_text("TRUNCATE piste;", "bad.sql")
    assert module.lint_sql_text("DELETE FROM piste;", "bad.sql")
    assert module.lint_sql_text("ALTER TABLE piste DROP COLUMN geom;", "bad.sql")
    assert not module.lint_sql_text("DELETE FROM piste WHERE id='x';", "safe.sql")
    assert not module.lint_sql_text(
        "CREATE TABLE IF NOT EXISTS example(id integer);",
        "safe-migration.sql", migration=True,
    )
    assert module.lint_sql_text(
        "UPDATE piste SET name='x' WHERE id='x';",
        "unsafe-migration.sql", migration=True,
    )


def _legacy_snapshot(connection):
    columns = connection.execute(
        "SELECT table_name, column_name, ordinal_position, data_type, udt_name, "
        "is_nullable, column_default "
        "FROM information_schema.columns "
        "WHERE table_schema='public' AND table_name = ANY(%s) "
        "ORDER BY table_name, ordinal_position",
        (list(LEGACY_TABLES),),
    ).fetchall()
    constraints = connection.execute(
        "SELECT rel.relname, con.conname, pg_get_constraintdef(con.oid) "
        "FROM pg_constraint con "
        "JOIN pg_class rel ON rel.oid=con.conrelid "
        "JOIN pg_namespace ns ON ns.oid=rel.relnamespace "
        "WHERE ns.nspname='public' AND rel.relname = ANY(%s) "
        "ORDER BY rel.relname, con.conname",
        (list(LEGACY_TABLES),),
    ).fetchall()
    indexes = connection.execute(
        "SELECT tablename, indexname, indexdef FROM pg_indexes "
        "WHERE schemaname='public' AND tablename = ANY(%s) "
        "ORDER BY tablename, indexname",
        (list(LEGACY_TABLES),),
    ).fetchall()
    # This one additive index is explicitly allowed to accelerate resort/date history reads.
    indexes = [row for row in indexes if row[1] != "piste_prediction_piste_valid_idx"]
    triggers = connection.execute(
        "SELECT rel.relname, trg.tgname, pg_get_triggerdef(trg.oid) "
        "FROM pg_trigger trg JOIN pg_class rel ON rel.oid=trg.tgrelid "
        "JOIN pg_namespace ns ON ns.oid=rel.relnamespace "
        "WHERE ns.nspname='public' AND rel.relname = ANY(%s) AND NOT trg.tgisinternal "
        "ORDER BY rel.relname, trg.tgname",
        (list(LEGACY_TABLES),),
    ).fetchall()
    counts = {}
    for table in LEGACY_TABLES:
        counts[table] = connection.execute(
            sql.SQL("SELECT COUNT(*) FROM {}").format(sql.Identifier(table))
        ).fetchone()[0]
    return {"columns": columns, "constraints": constraints, "indexes": indexes, "triggers": triggers, "counts": counts}


def _create_legacy_schema(connection):
    statements = [
        """CREATE TABLE resort(
            id text PRIMARY KEY,
            name text NOT NULL CHECK(id IN ('formigal','panticosa'))
        )""",
        """CREATE TABLE piste(
            id text PRIMARY KEY,
            resort_id text NOT NULL REFERENCES resort(id),
            sector text NOT NULL,
            official_name text NOT NULL,
            difficulty text,
            upper_m integer,
            lower_m integer,
            cota_max_m integer,
            cota_min_m integer,
            length_m double precision,
            elevation_source text,
            length_source text,
            geometry_source text NOT NULL DEFAULT 'not_available',
            elevation_status text NOT NULL DEFAULT 'unverified_proxy',
            length_status text NOT NULL DEFAULT 'unverified_proxy',
            geometry_status text NOT NULL DEFAULT 'unverified_proxy',
            geom geometry(LineString,4326)
        )""",
        """CREATE TABLE forecast_run(
            id bigserial PRIMARY KEY,
            created_at timestamptz NOT NULL DEFAULT now(),
            provider text NOT NULL,
            model_version text NOT NULL,
            mode text NOT NULL
        )""",
        """CREATE TABLE piste_prediction(
            id bigserial PRIMARY KEY,
            run_id bigint REFERENCES forecast_run(id),
            piste_id text REFERENCES piste(id),
            valid_at timestamptz NOT NULL,
            horizon_hours integer NOT NULL CHECK(horizon_hours IN (24,48,72,168,336)),
            swe_p10 real, swe_p50 real, swe_p90 real,
            continuity_probability real, ros_risk_index real,
            operational_status text NOT NULL DEFAULT 'unknown'
        )""",
        """CREATE TABLE normalized_observation(
            id bigserial PRIMARY KEY,
            source_family text NOT NULL CHECK(source_family IN ('aramon','infonieve','aemet','saih','open_meteo','manual')),
            source_id text NOT NULL,
            source_record_id text NOT NULL,
            resort_id text NOT NULL REFERENCES resort(id),
            variable text NOT NULL CHECK(variable IN (
                'snow_depth','snow_water_equivalent','air_temperature','precipitation',
                'rain','snowfall','wind_speed','piste_open_status','lift_open_status'
            )),
            value jsonb NOT NULL,
            unit text NOT NULL,
            observed_at timestamptz NOT NULL,
            valid_at timestamptz,
            ingested_at timestamptz NOT NULL DEFAULT now(),
            quality_flag text NOT NULL DEFAULT 'unchecked'
                CHECK(quality_flag IN ('unchecked','accepted','suspect','rejected')),
            license_or_terms text NOT NULL,
            payload_sha256 char(64) NOT NULL CHECK(payload_sha256 ~ '^[0-9A-Fa-f]{64}$'),
            UNIQUE(source_family, source_id, source_record_id)
        )""",
    ]
    for statement in statements:
        connection.execute(statement)
    connection.execute("INSERT INTO resort(id,name) VALUES ('formigal','Formigal')")
    run_id = connection.execute(
        "INSERT INTO forecast_run(provider,model_version,mode) VALUES ('open_meteo','0.6.1','demo') RETURNING id"
    ).fetchone()[0]
    connection.execute(
        "INSERT INTO piste(id,resort_id,sector,official_name,difficulty) VALUES ('piste-ci','formigal','Anayet','Pista CI','blue')"
    )
    connection.execute(
        "INSERT INTO piste_prediction(run_id,piste_id,valid_at,horizon_hours) VALUES (%s,'piste-ci',now(),24)",
        (run_id,),
    )
    connection.execute(
        """INSERT INTO normalized_observation(
            source_family,source_id,source_record_id,resort_id,variable,value,unit,
            observed_at,license_or_terms,payload_sha256
        ) VALUES ('open_meteo','ci','record-1','formigal','air_temperature',
                  '{"value":-2}'::jsonb,'degC',now(),'fixture-only',%s)""",
        ("a" * 64,),
    )


@pytest.mark.integration
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="isolated PostGIS DATABASE_URL required")
def test_production_simulation_adds_weather_tables_without_changing_legacy_schema():
    """Simulate a legacy production DB and prove additive convergence on real PostGIS."""
    if not os.getenv("MIGRATION_TEST_POSTGIS"):
        pytest.skip("migration production simulation runs only in the isolated PostGIS CI job")
    base_url = os.environ["DATABASE_URL"]
    admin = psycopg.connect(base_url, autocommit=True)
    database_name = "nivo_migration_" + uuid.uuid4().hex[:10]
    params = conninfo_to_dict(base_url)
    params["dbname"] = database_name
    simulation_url = make_conninfo(**params)
    connection = None
    try:
        admin.execute(
            sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(sql.Identifier(database_name))
        )
        connection = psycopg.connect(simulation_url)
        connection.execute("CREATE EXTENSION postgis")
        _create_legacy_schema(connection)
        connection.commit()

        before = _legacy_snapshot(connection)
        assert before["counts"]["resort"] == 1
        assert before["counts"]["piste"] == 1
        assert before["counts"]["forecast_run"] == 1
        assert before["counts"]["piste_prediction"] == 1
        assert before["counts"]["normalized_observation"] == 1
        assert before["counts"]["spatial_ref_sys"] > 0

        versions = migrate.apply_migrations(connection)
        assert versions == [
            "0001_weather_snapshot_tables",
            "20261215_001_nwp_forecasts",
            "20261217_001_continuous_feed_snapshots",
            "20261217_002_erhin_historical_provenance",
            "20261221_003_forecast_run_provenance",
        ]
        after = _legacy_snapshot(connection)
        assert after == before

        ready = psycopg.connect(simulation_url, autocommit=True)
        try:
            ready.execute("BEGIN READ ONLY")
            ready.execute("SET LOCAL statement_timeout = '2000ms'")
            result = migrate.verify_schema(ready)
            ready.rollback()
        finally:
            ready.close()
        assert result["status"] == "ready"
        assert not result["missing_tables"]
        assert not result["missing_columns"]

        new_tables = (
            "weather_snapshot", "weather_snapshot_hourly", "weather_snapshot_capture",
            "nwp_forecast_run", "nwp_forecast_value", "continuous_feed_snapshots",
            "forecast_run_provenance", "schema_migrations",
        )
        def new_snapshot():
            return {
                "columns": connection.execute(
                    "SELECT table_name,column_name,ordinal_position,data_type,udt_name "
                    "FROM information_schema.columns WHERE table_schema='public' "
                    "AND table_name = ANY(%s) ORDER BY table_name,ordinal_position",
                    (list(new_tables),),
                ).fetchall(),
                "indexes": connection.execute(
                    "SELECT tablename,indexname,indexdef FROM pg_indexes WHERE schemaname='public' "
                    "AND tablename = ANY(%s) ORDER BY tablename,indexname",
                    (list(new_tables),),
                ).fetchall(),
                "counts": {
                    table: connection.execute(
                        sql.SQL("SELECT COUNT(*) FROM {}").format(sql.Identifier(table))
                    ).fetchone()[0]
                    for table in new_tables
                },
            }

        first_new_state = new_snapshot()
        migrate.apply_migrations(connection)
        second_new_state = new_snapshot()
        assert second_new_state == first_new_state
        assert _legacy_snapshot(connection) == before

        connection.execute("DROP TABLE weather_snapshot_capture")
        connection.commit()
        migrate.apply_migrations(connection)
        assert connection.execute(
            "SELECT to_regclass('public.weather_snapshot_capture')"
        ).fetchone()[0] == "weather_snapshot_capture"
        connection.execute("DROP TABLE nwp_forecast_value")
        connection.commit()
        migrate.apply_migrations(connection)
        assert connection.execute(
            "SELECT to_regclass('public.nwp_forecast_value')"
        ).fetchone()[0] == "nwp_forecast_value"
        assert _legacy_snapshot(connection) == before
    finally:
        if connection is not None:
            connection.close()
        admin.execute(
            sql.SQL("DROP DATABASE IF EXISTS {}").format(sql.Identifier(database_name))
        )
        admin.close()



def test_local_development_migration_gate_only_accepts_local_database(monkeypatch):
    from app.migrate import _local_development_migration_allowed
    monkeypatch.setenv("MIGRATE_ENV", "development")
    assert _local_development_migration_allowed("postgresql://nieve:pw@db:5432/nieve") is True
    assert _local_development_migration_allowed("postgresql://nieve:pw@localhost:5432/nieve") is True
    assert _local_development_migration_allowed("postgresql://nieve:pw@production.example:5432/nieve") is False
    monkeypatch.delenv("MIGRATE_ENV")
    assert _local_development_migration_allowed("postgresql://nieve:pw@db:5432/nieve") is False
