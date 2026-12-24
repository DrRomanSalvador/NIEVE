"""Versioned, additive PostgreSQL migrations for NIEVE.

The CLI never prints connection strings. Production apply is guarded by
MIGRATE_CONFIRM=I_HAVE_A_BACKUP; --dry-run and --verify are read-only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path
from urllib.parse import urlparse

import psycopg

def _project_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if (parent / "database" / "migrations").is_dir():
            return parent
    raise RuntimeError("project root with database/migrations not found")


ROOT = _project_root()
MIGRATIONS_DIR = ROOT / "database" / "migrations"
SCHEMA_MIGRATIONS_DDL = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version text PRIMARY KEY,
    checksum char(64) NOT NULL CHECK (checksum ~ '^[0-9a-f]{64}$'),
    applied_at timestamptz NOT NULL DEFAULT now()
)
"""
REQUIRED_COLUMNS = {
    "weather_snapshot": {
        "snapshot_sha256", "snapshot_id", "coordinates", "hour_count",
        "start_time", "end_time", "created_at",
    },
    "weather_snapshot_hourly": {
        "snapshot_sha256", "hour_index", "valid_at", "temperature_c",
        "precip_mm", "rain_mm", "snowfall_cm", "wind_kmh", "radiation_wm2",
    },
    "forecast_run_provenance": {"run_id", "weather_snapshot_sha256", "created_at"},
    "weather_snapshot_capture": {
        "capture_id", "snapshot_sha256", "fetched_at", "snapshot_at",
        "ingested_at", "source", "data_type", "provenance_status", "stale",
        "synthetic", "served_from_cache", "fallback_reason", "source_payload",
        "source_payload_bytes", "source_payload_sha256",
    },
    "nwp_forecast_run": {
        "id", "source_id", "model_id", "model_family", "stream", "product_type",
        "dependence_group", "transport_mirror", "run_issued_at", "retrieved_at",
        "grid_resolution_degrees", "source_url", "raw_sha256", "raw_bytes",
        "license_status", "attribution",
    },
    "nwp_forecast_value": {
        "id", "run_id", "member_id", "parameter", "step_start_hours",
        "step_end_hours", "step_range", "valid_at", "value", "units",
        "grid_latitude", "grid_longitude", "grid_distance_km",
        "spatial_support", "level_type",
    },
    "continuous_feed_snapshots": {
        "source", "status", "fetched_at", "source_url", "extra_json",
        "payload_json", "last_success_at", "last_success_payload_json",
        "last_success_status", "updated_at",
    },
    "stratospheric_forecast_run": {
        "id", "source_id", "model_id", "stream", "product_type", "run_issued_at",
        "retrieved_at", "source_url", "transport_mirror", "raw_sha256", "raw_bytes",
        "license_status", "attribution", "spatial_support",
    },
    "stratospheric_forecast_value": {
        "id", "run_id", "lead_hours", "valid_at", "parameter", "level_hpa",
        "latitude_deg", "value", "units", "diagnostic", "n_grid_points",
        "longitude_coverage_deg",
    },
    "schema_migrations": {"version", "checksum", "applied_at"},
}


def migration_files() -> list[Path]:
    """Return every SQL migration whose filename starts with a numeric version prefix.

    Historical migrations use a four-digit prefix (0001_...). Later migrations
    use calendar versions (20261215_001_...). A four-digit-only glob silently
    skipped those newer files, leaving production tables such as NWP absent.
    """
    files = []
    for path in MIGRATIONS_DIR.glob("*.sql"):
        prefix = path.name.split("_", 1)[0]
        if prefix.isdigit():
            files.append(path)
    return sorted(files, key=lambda path: path.name)


def _load_migrations() -> list[dict]:
    migrations = []
    for path in migration_files():
        raw = path.read_bytes()
        migrations.append({
            "version": path.stem,
            "path": path,
            "sql": raw.decode("utf-8"),
            "checksum": hashlib.sha256(raw).hexdigest(),
        })
    return migrations


def _statements(sql: str) -> list[str]:
    return [part.strip() for part in sql.split(";") if part.strip()]


def render_plan() -> str:
    lines = ["BEGIN;", SCHEMA_MIGRATIONS_DDL.strip() + ";"]
    for migration in _load_migrations():
        lines.append(f"-- migration: {migration['version']}")
        lines.append(migration["sql"].strip())
        lines.append(
            "INSERT INTO schema_migrations (version, checksum) "
            f"VALUES ('{migration['version']}', '{migration['checksum']}') "
            "ON CONFLICT (version) DO NOTHING;"
        )
    lines.append("COMMIT;")
    return "\n\n".join(lines) + "\n"


def apply_migrations(connection: psycopg.Connection) -> list[str]:
    """Apply additive migrations in one transaction; rerun idempotent SQL to heal partial schemas."""
    postgis_enabled = connection.execute(
        "SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname='postgis')"
    ).fetchone()[0]
    if not postgis_enabled:
        raise RuntimeError("PostGIS must be enabled before applying NIEVE migrations")
    applied = []
    connection.execute(SCHEMA_MIGRATIONS_DDL)
    for migration in _load_migrations():
        existing = connection.execute(
            "SELECT checksum FROM schema_migrations WHERE version = %s",
            (migration["version"],),
        ).fetchone()
        if existing and existing[0].strip() != migration["checksum"]:
            raise RuntimeError(f"migration checksum mismatch: {migration['version']}")
        # Re-run even when recorded: every statement is CREATE ... IF NOT EXISTS,
        # so a partially restored schema converges without touching existing tables.
        for statement in _statements(migration["sql"]):
            connection.execute(statement, prepare=False)
        if not existing:
            connection.execute(
                "INSERT INTO schema_migrations (version, checksum) VALUES (%s, %s)",
                (migration["version"], migration["checksum"]),
            )
        applied.append(migration["version"])
    connection.commit()
    return applied


def verify_schema(connection: psycopg.Connection) -> dict:
    extension = connection.execute(
        "SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname='postgis')"
    ).fetchone()[0]
    present = {
        row[0] for row in connection.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname='public'"
        ).fetchall()
    }
    missing_tables = sorted(set(REQUIRED_COLUMNS) - present)
    missing_columns = {}
    for table, expected in REQUIRED_COLUMNS.items():
        if table not in present:
            continue
        actual = {
            row[0] for row in connection.execute(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_schema='public' AND table_name=%s",
                (table,),
            ).fetchall()
        }
        absent = sorted(expected - actual)
        if absent:
            missing_columns[table] = absent
    migrations_table = "schema_migrations" in present
    missing_migrations = []
    checksum_mismatches = []
    if not migrations_table:
        missing_migrations = [item["version"] for item in _load_migrations()]
    else:
        records = {
            row[0]: row[1].strip()
            for row in connection.execute(
                "SELECT version, checksum FROM schema_migrations"
            ).fetchall()
        }
        for item in _load_migrations():
            recorded = records.get(item["version"])
            if recorded is None:
                missing_migrations.append(item["version"])
            elif recorded != item["checksum"]:
                checksum_mismatches.append(item["version"])
    ready = (
        extension and migrations_table and not missing_tables and
        not missing_columns and not missing_migrations and not checksum_mismatches
    )
    return {
        "status": "ready" if ready else "schema_incomplete",
        "postgis_enabled": bool(extension),
        "schema_migrations_present": migrations_table,
        "missing_tables": missing_tables,
        "missing_columns": missing_columns,
        "missing_migrations": missing_migrations,
        "checksum_mismatches": checksum_mismatches,
    }


def _database_url() -> str:
    value = os.getenv("DATABASE_URL")
    if not value:
        raise RuntimeError("DATABASE_URL is required")
    return value


def _local_development_migration_allowed(url: str) -> bool:
    host = urlparse(url).hostname
    return os.getenv("MIGRATE_ENV") == "development" and host in {"db", "localhost", "127.0.0.1"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="NIEVE additive schema migration runner")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--dry-run", action="store_true", help="print planned SQL without connecting")
    modes.add_argument("--verify", action="store_true", help="verify schema using a READ ONLY transaction")
    parser.add_argument("command", nargs="?", choices=("apply",), help="apply migrations")
    args = parser.parse_args(argv)

    if args.dry_run:
        sys.stdout.write(render_plan())
        return 0
    if args.verify:
        try:
            with psycopg.connect(_database_url(), autocommit=True) as connection:
                connection.execute("BEGIN READ ONLY")
                connection.execute("SET LOCAL statement_timeout = '2000ms'")
                result = verify_schema(connection)
                connection.rollback()
            print(json.dumps(result, sort_keys=True))
            return 0 if result["status"] == "ready" else 1
        except Exception as exc:
            print(json.dumps({
                "status": "verification_error",
                "error_type": type(exc).__name__,
            }, sort_keys=True), file=sys.stderr)
            return 1
    if args.command != "apply":
        parser.error("select --dry-run, --verify, or apply")
    database_url = os.getenv("DATABASE_URL")
    if os.getenv("MIGRATE_CONFIRM") != "I_HAVE_A_BACKUP":
        if not database_url or not _local_development_migration_allowed(database_url):
            print("apply refused: verify backup and isolated restore, then set MIGRATE_CONFIRM=I_HAVE_A_BACKUP", file=sys.stderr)
            return 2
    if not database_url:
        print("apply refused: DATABASE_URL is required", file=sys.stderr)
        return 2
    try:
        with psycopg.connect(database_url) as connection:
            versions = apply_migrations(connection)
        with psycopg.connect(database_url, autocommit=True) as connection:
            connection.execute("BEGIN READ ONLY")
            connection.execute("SET LOCAL statement_timeout = '2000ms'")
            result = verify_schema(connection)
            connection.rollback()
        result["applied_or_rechecked"] = versions
        print(json.dumps(result, sort_keys=True))
        return 0 if result["status"] == "ready" else 1
    except Exception as exc:
        print(json.dumps({
            "status": "apply_error",
            "error_type": type(exc).__name__,
        }, sort_keys=True), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
