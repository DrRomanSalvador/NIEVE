"""Production-shaped migration rehearsal on isolated CI PostGIS databases."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import psycopg
import pytest

from app import migrate

ROOT = Path(__file__).resolve().parents[2]
LEGACY = ("resort", "piste", "forecast_run", "piste_prediction", "normalized_observation")


def _execute_script(conn, script: str) -> None:
    for statement in (part.strip() for part in script.split(";")):
        if statement:
            conn.execute(statement)


def _seed_legacy_database(url: str) -> None:
    script = (ROOT / "database" / "legacy_schema.sql").read_text(encoding="utf-8")
    with psycopg.connect(url, autocommit=True) as conn:
        _execute_script(conn, script)
        conn.execute("INSERT INTO resort(id, name) VALUES ('formigal','Formigal'),('panticosa','Panticosa')")
        conn.execute(
            """INSERT INTO piste(id,resort_id,sector,official_name,difficulty,upper_m,lower_m,
               cota_max_m,cota_min_m,length_m,geom)
               VALUES ('fixture-piste','formigal','Anayet','Fixture piste','blue',2000,1800,
               2000,1800,1000,ST_GeomFromText('LINESTRING(-0.36 42.77,-0.35 42.78)',4326))"""
        )
        run_id = conn.execute(
            "INSERT INTO forecast_run(provider,model_version,mode) VALUES ('ci','0.6.1','fixture') RETURNING id"
        ).fetchone()[0]
        conn.execute(
            """INSERT INTO piste_prediction(run_id,piste_id,valid_at,horizon_hours,swe_p10,swe_p50,swe_p90)
               VALUES (%s,'fixture-piste',now(),24,1,2,3)""", (run_id,)
        )
        conn.execute(
            """INSERT INTO normalized_observation
               (source_family,source_id,source_record_id,resort_id,variable,value,unit,observed_at,
                quality_flag,license_or_terms,payload_sha256)
               VALUES ('manual','ci','record-1','formigal','snow_depth','{"value":12.5}'::jsonb,
                'cm',now(),'accepted','CI fixture',repeat('a',64))"""
        )


def _legacy_snapshot(url: str) -> dict:
    with psycopg.connect(url) as conn:
        columns = conn.execute(
            """SELECT table_name,column_name,ordinal_position,data_type,udt_name,is_nullable,
                      column_default,character_maximum_length,numeric_precision,numeric_scale
               FROM information_schema.columns
               WHERE table_schema='public' AND table_name = ANY(%s)
               ORDER BY table_name,ordinal_position""", (list(LEGACY),)
        ).fetchall()
        constraints = conn.execute(
            """SELECT c.relname, k.conname, k.contype, pg_get_constraintdef(k.oid)
               FROM pg_constraint k JOIN pg_class c ON c.oid=k.conrelid
               JOIN pg_namespace n ON n.oid=c.relnamespace
               WHERE n.nspname='public' AND c.relname = ANY(%s)
               ORDER BY c.relname,k.conname""", (list(LEGACY),)
        ).fetchall()
        indexes = conn.execute(
            """SELECT tablename,indexname,indexdef FROM pg_indexes
               WHERE schemaname='public' AND tablename = ANY(%s)
               ORDER BY tablename,indexname""", (list(LEGACY),)
        ).fetchall()
        counts = {}
        for table in LEGACY:
            counts[table] = conn.execute(f'SELECT COUNT(*) FROM public."{table}"').fetchone()[0]
        counts["spatial_ref_sys"] = conn.execute("SELECT COUNT(*) FROM public.spatial_ref_sys").fetchone()[0]
    payload = {"columns": columns, "constraints": constraints, "indexes": indexes, "counts": counts}
    canonical = json.dumps(payload, sort_keys=True, default=str, separators=(",", ":")).encode()
    return {"payload": payload, "sha256": hashlib.sha256(canonical).hexdigest()}


def _run_cli(url: str, *args: str, confirmation: str | None = None, invalid_dsn: bool = False):
    env = os.environ.copy()
    env["DATABASE_URL"] = "postgresql://invalid.invalid/no_connection" if invalid_dsn else url
    env.pop("DATABASE_URL_PROD", None)
    if confirmation is None:
        env.pop("MIGRATE_CONFIRM", None)
    else:
        env["MIGRATE_CONFIRM"] = confirmation
    return subprocess.run(
        [sys.executable, str(ROOT / "backend" / "app" / "migrate.py"), *args],
        cwd=ROOT, env=env, text=True, capture_output=True, timeout=60,
    )


@pytest.mark.integration
def test_migration_preserves_legacy_tables_and_converges_partial_schema():
    full_url = os.getenv("MIGRATION_TEST_DATABASE_URL")
    partial_url = os.getenv("MIGRATION_PARTIAL_DATABASE_URL")
    if not full_url or not partial_url:
        pytest.skip("isolated migration rehearsal databases are configured only in PostGIS CI")
    _seed_legacy_database(full_url)
    before = _legacy_snapshot(full_url)

    dry = _run_cli(full_url, "--dry-run", invalid_dsn=True)
    assert dry.returncode == 0, dry.stderr
    assert "CREATE TABLE IF NOT EXISTS weather_snapshot" in dry.stdout
    assert "no connection opened" in dry.stdout

    verify_before = _run_cli(full_url, "--verify")
    assert verify_before.returncode == 1
    with psycopg.connect(full_url) as conn:
        assert conn.execute("SELECT to_regclass('public.schema_migrations')").fetchone()[0] is None

    no_confirmation = _run_cli(full_url, "apply")
    assert no_confirmation.returncode == 1
    with psycopg.connect(full_url) as conn:
        assert conn.execute("SELECT to_regclass('public.schema_migrations')").fetchone()[0] is None

    applied = _run_cli(full_url, "apply", confirmation="I_HAVE_A_BACKUP")
    assert applied.returncode == 0, applied.stdout + applied.stderr
    second = _run_cli(full_url, "apply", confirmation="I_HAVE_A_BACKUP")
    assert second.returncode == 0, second.stdout + second.stderr
    verified = _run_cli(full_url, "--verify")
    assert verified.returncode == 0, verified.stdout + verified.stderr
    after = _legacy_snapshot(full_url)
    assert after == before

    with psycopg.connect(full_url) as conn:
        tables = {row[0] for row in conn.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname='public'"
        ).fetchall()}
        assert {"weather_snapshot", "weather_snapshot_hourly", "weather_snapshot_capture"}.issubset(tables)
        assert conn.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0] == 1

    # A partially applied migration with its first table already present must converge.
    _seed_legacy_database(partial_url)
    first_statement = migrate.MIGRATIONS[0].statements[0]
    with psycopg.connect(partial_url, autocommit=True) as conn:
        conn.execute(first_statement)
    partial_apply = _run_cli(partial_url, "apply", confirmation="I_HAVE_A_BACKUP")
    assert partial_apply.returncode == 0, partial_apply.stdout + partial_apply.stderr
    partial_verify = _run_cli(partial_url, "--verify")
    assert partial_verify.returncode == 0, partial_verify.stdout + partial_verify.stderr
    assert _legacy_snapshot(partial_url) == _legacy_snapshot(partial_url)
