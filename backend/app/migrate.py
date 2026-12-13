#!/usr/bin/env python3
"""Versioned, additive PostgreSQL migrations for NIEVE.

--dry-run never connects. --verify uses a READ ONLY transaction.
Applying migrations requires MIGRATE_CONFIRM=I_HAVE_A_BACKUP.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import psycopg

ROOT = Path(__file__).resolve().parents[2]
MIGRATIONS_DIR = ROOT / "database" / "migrations"
CONFIRMATION = "I_HAVE_A_BACKUP"
SCHEMA_MIGRATIONS_SQL = """
CREATE TABLE IF NOT EXISTS public.schema_migrations (
    version integer PRIMARY KEY,
    name text NOT NULL,
    checksum char(64) NOT NULL CHECK (checksum ~ '^[0-9a-f]{64}$'),
    applied_at timestamptz NOT NULL DEFAULT now()
)
"""
LEGACY_TABLES = (
    "resort", "piste", "forecast_run", "piste_prediction",
    "normalized_observation", "spatial_ref_sys",
)
REQUIRED_TABLES = LEGACY_TABLES + (
    "weather_snapshot", "weather_snapshot_hourly", "weather_snapshot_capture",
)
REQUIRED_INDEXES = (
    "weather_snapshot_hourly_valid_at_idx",
    "weather_snapshot_capture_snapshot_idx",
)
REQUIRED_COLUMNS = {
    "weather_snapshot": {"snapshot_sha256", "snapshot_id", "coordinates", "hour_count", "start_time", "end_time"},
    "weather_snapshot_hourly": {"snapshot_sha256", "hour_index", "valid_at", "temperature_c", "precip_mm", "rain_mm", "snowfall_cm", "wind_kmh", "radiation_wm2"},
    "weather_snapshot_capture": {"capture_id", "snapshot_sha256", "snapshot_at", "source", "data_type", "provenance_status", "synthetic"},
}


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    path: Path
    sql: str
    checksum: str
    statements: tuple[str, ...]


def split_sql(sql: str) -> tuple[str, ...]:
    return tuple(part.strip() for part in sql.split(";") if part.strip())


def load_migrations() -> tuple[Migration, ...]:
    migrations = []
    for path in sorted(MIGRATIONS_DIR.glob("[0-9][0-9][0-9]_*.sql")):
        match = re.match(r"^(\d{3})_(.+)\.sql$", path.name)
        if not match:
            continue
        raw = path.read_bytes()
        sql = raw.decode("utf-8")
        migrations.append(Migration(
            version=int(match.group(1)),
            name=match.group(2),
            path=path,
            sql=sql,
            checksum=hashlib.sha256(raw).hexdigest(),
            statements=split_sql(sql),
        ))
    versions = [item.version for item in migrations]
    if len(versions) != len(set(versions)):
        raise RuntimeError("duplicate migration version")
    return tuple(migrations)


MIGRATIONS = load_migrations()


def _database_url() -> str:
    value = os.getenv("DATABASE_URL") or os.getenv("DATABASE_URL_PROD")
    if not value:
        raise RuntimeError("DATABASE_URL is required")
    return value


def render_dry_run() -> str:
    chunks = [
        "-- DRY RUN: no connection opened and no SQL executed.",
        "BEGIN;",
        "SET LOCAL statement_timeout = '10000ms';",
        SCHEMA_MIGRATIONS_SQL.strip() + ";",
    ]
    for migration in MIGRATIONS:
        chunks.append(f"-- migration {migration.version}: {migration.name}; sha256={migration.checksum}")
        chunks.extend(statement + ";" for statement in migration.statements)
        chunks.append(
            "INSERT INTO public.schema_migrations(version, name, checksum) "
            f"VALUES ({migration.version}, '{migration.name}', '{migration.checksum}');"
        )
    chunks.append("COMMIT;")
    return "\n\n".join(chunks) + "\n"


def _verify_on_connection(conn: psycopg.Connection) -> dict:
    conn.execute("BEGIN READ ONLY")
    conn.execute("SET LOCAL statement_timeout = '5000ms'")
    available = conn.execute(
        "SELECT EXISTS (SELECT 1 FROM pg_available_extensions WHERE name='postgis')"
    ).fetchone()[0]
    installed = conn.execute(
        "SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname='postgis')"
    ).fetchone()[0]
    postgis_version = None
    if installed:
        postgis_version = conn.execute("SELECT postgis_lib_version()").fetchone()[0]
    tables = {row[0] for row in conn.execute(
        "SELECT tablename FROM pg_tables WHERE schemaname='public'"
    ).fetchall()}
    indexes = {row[0] for row in conn.execute(
        "SELECT indexname FROM pg_indexes WHERE schemaname='public'"
    ).fetchall()}
    missing_tables = sorted(set(REQUIRED_TABLES) - tables)
    missing_indexes = sorted(set(REQUIRED_INDEXES) - indexes)
    missing_columns = {}
    for table, expected in REQUIRED_COLUMNS.items():
        present = {row[0] for row in conn.execute(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_schema='public' AND table_name=%s", (table,)
        ).fetchall()}
        absent = sorted(expected - present)
        if absent:
            missing_columns[table] = absent
    applied = {}
    if "schema_migrations" in tables:
        applied = {
            row[0]: {"name": row[1], "checksum": row[2].strip()}
            for row in conn.execute(
                "SELECT version, name, checksum FROM public.schema_migrations ORDER BY version"
            ).fetchall()
        }
    migration_errors = []
    for migration in MIGRATIONS:
        record = applied.get(migration.version)
        if record is None:
            migration_errors.append(f"migration_{migration.version}_not_applied")
        elif record["checksum"] != migration.checksum:
            migration_errors.append(f"migration_{migration.version}_checksum_mismatch")
    conn.execute("ROLLBACK")
    if not available:
        status = "no_postgis_available"
    elif not installed:
        status = "postgis_not_enabled"
    elif missing_tables or missing_indexes or missing_columns or migration_errors:
        status = "schema_missing"
    else:
        status = "ready"
    return {
        "status": status,
        "postgis_available": available,
        "postgis_installed": installed,
        "postgis_version": postgis_version,
        "missing_tables": missing_tables,
        "missing_indexes": missing_indexes,
        "missing_columns": missing_columns,
        "migration_errors": migration_errors,
        "applied_versions": sorted(applied),
    }


def verify_database(database_url: str) -> dict:
    try:
        with psycopg.connect(database_url, autocommit=True, connect_timeout=3) as conn:
            return _verify_on_connection(conn)
    except Exception as exc:
        return {"status": "connection_error", "error_type": type(exc).__name__}


def _check_preconditions(conn: psycopg.Connection) -> None:
    available = conn.execute(
        "SELECT EXISTS (SELECT 1 FROM pg_available_extensions WHERE name='postgis')"
    ).fetchone()[0]
    installed = conn.execute(
        "SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname='postgis')"
    ).fetchone()[0]
    if not available:
        raise RuntimeError("PostGIS extension files are unavailable")
    if not installed:
        raise RuntimeError("PostGIS extension is not enabled")
    tables = {row[0] for row in conn.execute(
        "SELECT tablename FROM pg_tables WHERE schemaname='public'"
    ).fetchall()}
    missing = sorted(set(LEGACY_TABLES) - tables)
    if missing:
        raise RuntimeError("legacy schema precondition failed: " + ",".join(missing))


def apply_migrations(database_url: str, confirmation: str) -> dict:
    if confirmation != CONFIRMATION:
        raise PermissionError("MIGRATE_CONFIRM must equal I_HAVE_A_BACKUP")
    migrations = MIGRATIONS
    with psycopg.connect(database_url, autocommit=True, connect_timeout=5) as conn:
        conn.execute("BEGIN")
        try:
            conn.execute("SET LOCAL statement_timeout = '10000ms'")
            _check_preconditions(conn)
            conn.execute(SCHEMA_MIGRATIONS_SQL)
            for migration in migrations:
                row = conn.execute(
                    "SELECT checksum FROM public.schema_migrations WHERE version=%s",
                    (migration.version,),
                ).fetchone()
                if row:
                    if row[0].strip() != migration.checksum:
                        raise RuntimeError(f"migration {migration.version} checksum mismatch")
                    continue
                for statement in migration.statements:
                    conn.execute(statement)
                conn.execute(
                    "INSERT INTO public.schema_migrations(version, name, checksum) VALUES (%s, %s, %s)",
                    (migration.version, migration.name, migration.checksum),
                )
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
    result = verify_database(database_url)
    if result["status"] != "ready":
        raise RuntimeError("post-apply verification failed: " + json.dumps(result, sort_keys=True))
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--dry-run", action="store_true", help="print SQL only; do not connect")
    modes.add_argument("--verify", action="store_true", help="verify schema in a READ ONLY transaction")
    parser.add_argument("command", nargs="?", choices=("apply",), default="apply")
    args = parser.parse_args(argv)
    if args.dry_run:
        sys.stdout.write(render_dry_run())
        return 0
    try:
        url = _database_url()
        if args.verify:
            result = verify_database(url)
            print(json.dumps(result, sort_keys=True))
            return 0 if result["status"] == "ready" else 1
        result = apply_migrations(url, os.getenv("MIGRATE_CONFIRM", ""))
        print(json.dumps(result, sort_keys=True))
        return 0
    except Exception as exc:
        print(json.dumps({"status": "error", "error_type": type(exc).__name__, "detail": str(exc)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
