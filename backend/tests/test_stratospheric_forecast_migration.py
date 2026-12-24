"""Stratospheric forecast migration: additive schema and rollback contract."""
import os
import uuid
from pathlib import Path

import psycopg
import pytest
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
def test_upgrade_idempotent_constraints_and_rollback():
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
        run = con.execute(
            """INSERT INTO stratospheric_forecast_run
               (source_id,model_id,stream,product_type,run_issued_at,retrieved_at,source_url,
                transport_mirror,raw_sha256,raw_bytes,license_status,attribution,spatial_support)
               VALUES ('ECMWF_STRATOSPHERE_10HPA','ifs','oper','fc',now(),now(),'https://ecmwf.int',
                       'google',%s,100,'CC_BY_4_0','ECMWF','GLOBAL_ZONAL_CIRCLE_60N_10HPA')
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
