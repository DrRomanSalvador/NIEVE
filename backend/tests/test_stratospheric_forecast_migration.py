"""Stratospheric forecast migration: additive schema and rollback contract."""
import os
import uuid
from pathlib import Path

import psycopg
import pytest
from datetime import datetime, timedelta, timezone

from app import stratospheric_forecast as sf
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo

from app import migrate

ROOT = Path(__file__).resolve().parents[2]
VERSION = "20261224_004_stratospheric_forecasts"
TABLES = {"stratospheric_forecast_run", "stratospheric_forecast_value"}


def test_migration_is_additive_and_rollback_is_separate():
    text = (ROOT / "database/migrations" / f"{VERSION}.sql").read_text()
    assert "DROP TABLE" not in text.upper() and "TRUNCATE" not in text.upper()
    assert (ROOT / "database/rollbacks" / f"{VERSION}.down.sql").is_file()
    assert TABLES <= set(migrate.REQUIRED_COLUMNS)


@pytest.mark.integration
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="isolated PostgreSQL DATABASE_URL required")
def test_upgrade_idempotent_constraints_and_rollback(monkeypatch):
    base = os.environ["DATABASE_URL"]
    admin = psycopg.connect(base, autocommit=True)
    if not admin.execute("SELECT EXISTS (SELECT 1 FROM pg_available_extensions WHERE name='postgis')").fetchone()[0]:
        admin.close()
        pytest.skip("PostGIS extension is required; run in the PostGIS integration job")
    name = "stratosphere_" + uuid.uuid4().hex[:10]
    params = conninfo_to_dict(base)
    params["dbname"] = name
    url = make_conninfo(**params)
    admin.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(sql.Identifier(name)))
    try:
        con = psycopg.connect(url)
        con.execute("CREATE EXTENSION IF NOT EXISTS postgis")
        con.commit()
        con.execute((ROOT / "database/init.sql").read_text(), prepare=False)
        con.commit()
        assert VERSION in migrate.apply_migrations(con)
        migrate.apply_migrations(con)
        tables = {r[0] for r in con.execute("SELECT tablename FROM pg_tables WHERE schemaname='public'")}
        assert TABLES <= tables
        monkeypatch.setenv("DATABASE_URL", url)
        cycle = datetime(2026, 12, 24, 12, tzinfo=timezone.utc)
        bundle_values = []
        for lead in sf.STEPS_HOURS:
            for parameter, units, value, diagnostic in (
                ("u", "m s**-1", 8.0, "ZONAL_MEAN_U_WIND_60N_10HPA"),
                ("t", "K", 220.0, "ZONAL_MEAN_TEMPERATURE_60N_10HPA"),
                ("z", "m", 100.0, "WAVE1_GEOPOTENTIAL_HEIGHT_AMPLITUDE_60N_10HPA"),
                ("z_wave2", "m", 50.0, "WAVE2_GEOPOTENTIAL_HEIGHT_AMPLITUDE_60N_10HPA"),
            ):
                bundle_values.append({
                    "lead_hours": lead, "parameter": parameter,
                    "valid_at_utc": (cycle + timedelta(hours=lead)).isoformat(),
                    "latitude_deg": 60.0, "n_grid_points": 1440,
                    "longitude_coverage_deg": 359.75, "value": value,
                    "units": units, "diagnostic": diagnostic,
                })
        bundle = {
            "status": "AVAILABLE", "persistable": True, "source_id": sf.SOURCE_ID,
            "model_id": "gfs", "model_family": "GFS", "stream": "pgrb2_0p25", "product_type": "forecast",
            "run_issued_at_utc": cycle.isoformat(), "retrieved_at_utc": "2026-12-24T20:00:00+00:00",
            "source_url": sf.SOURCE_URL, "transport_mirror": "nomads",
            "raw_sha256": "c" * 64, "raw_bytes": 1000, "license_status": sf.LICENSE_STATUS,
            "attribution": sf.ATTRIBUTION, "spatial_support": "GLOBAL_ZONAL_CIRCLE_60N_10HPA",
            "level_hpa": 10, "values": bundle_values,
        }
        first_persist = sf.persist_bundle(bundle)
        second_persist = sf.persist_bundle(bundle)
        assert first_persist["persisted"] is True, first_persist
        assert second_persist["persisted"] is True
        assert first_persist["run_id"] == second_persist["run_id"]
        assert first_persist["values"] == 60
        tampered = {**bundle, "values": [dict(row) for row in bundle_values]}
        tampered["values"][0]["value"] = 99.0
        rejected = sf.persist_bundle(tampered)
        assert rejected["persisted"] is False
        assert rejected["error_type"] == "RuntimeError"

        run = con.execute(
            """INSERT INTO stratospheric_forecast_run
               (source_id,model_id,stream,product_type,run_issued_at,retrieved_at,source_url,
                transport_mirror,raw_sha256,raw_bytes,license_status,attribution,spatial_support)
               VALUES ('NOAA_GFS_STRATOSPHERE_10HPA','gfs','pgrb2_0p25','forecast',now(),now(),'https://nomads.ncep.noaa.gov',
                       'nomads',%s,100,'NOAA_PUBLIC_DATA','NOAA/NCEP','GLOBAL_ZONAL_CIRCLE_60N_10HPA')
               RETURNING id""", ("a"*64,)).fetchone()[0]
        con.execute(
            """INSERT INTO stratospheric_forecast_value
               (run_id,lead_hours,valid_at,parameter,level_hpa,latitude_deg,value,units,
                diagnostic,n_grid_points,longitude_coverage_deg)
               VALUES (%s,24,now(),'u',10,60,-2,'m s**-1','ZONAL_MEAN_U',1440,359.75)""", (run,))
        with pytest.raises(psycopg.errors.CheckViolation):
            con.execute(
                """INSERT INTO stratospheric_forecast_value
                   (run_id,lead_hours,valid_at,parameter,level_hpa,latitude_deg,value,units,
                    diagnostic,n_grid_points,longitude_coverage_deg)
                   VALUES (%s,48,now(),'u',850,60,2,'m s**-1','bad_level',1440,359.75)""", (run,))
        con.rollback()
        con.execute((ROOT / "database/rollbacks" / f"{VERSION}.down.sql").read_text())
        con.commit()
        left = {r[0] for r in con.execute("SELECT tablename FROM pg_tables WHERE schemaname='public'")}
        assert not TABLES & left
        assert VERSION in migrate.apply_migrations(con)
        con.close()
    finally:
        admin.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name)))
        admin.close()
