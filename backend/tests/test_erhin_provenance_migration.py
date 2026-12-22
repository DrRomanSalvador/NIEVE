"""ERHIN provenance migration on an isolated database: upgrade, idempotence, constraints, rollback."""
import os
import uuid
from pathlib import Path

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo

from app import migrate

ROOT = Path(__file__).resolve().parents[2]
VERSION = "20261217_002_erhin_historical_provenance"
TABLES = {"erhin_source_artifact", "erhin_acquisition_attempt", "erhin_observation"}


def _apply_base_schema(con):
    """Start isolated migration tests from the same base schema as the app."""
    con.execute((ROOT / "database/init.sql").read_text(encoding="utf-8"), prepare=False)
    con.commit()


def test_migration_is_additive_and_rollback_is_separate():
    text = (ROOT / "database/migrations" / f"{VERSION}.sql").read_text()
    assert "DROP TABLE" not in text.upper() and "TRUNCATE" not in text.upper()
    assert (ROOT / "database/rollbacks" / f"{VERSION}.down.sql").is_file()
    assert not TABLES & set(migrate.REQUIRED_COLUMNS), "must not change production readiness before apply"


@pytest.mark.integration
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="isolated PostgreSQL DATABASE_URL required")
def test_upgrade_idempotent_constrained_and_rollback():
    base = os.environ["DATABASE_URL"]
    admin = psycopg.connect(base, autocommit=True)
    if not admin.execute("SELECT EXISTS (SELECT 1 FROM pg_available_extensions WHERE name = 'postgis')").fetchone()[0]:
        admin.close()
        pytest.skip("PostGIS extension is required; run in the PostGIS integration job")
    name = "erhin_prov_" + uuid.uuid4().hex[:10]
    params = conninfo_to_dict(base)
    params["dbname"] = name
    url = make_conninfo(**params)
    admin.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(sql.Identifier(name)))
    try:
        con = psycopg.connect(url)
        con.execute("CREATE EXTENSION IF NOT EXISTS postgis")
        con.commit()
        _apply_base_schema(con)
        first = migrate.apply_migrations(con)
        assert VERSION in first
        migrate.apply_migrations(con)  # re-apply must not raise (idempotent DDL)
        tables = {r[0] for r in con.execute("SELECT tablename FROM pg_tables WHERE schemaname='public'")}
        assert TABLES <= tables
        sha = "a" * 64
        ins = ("INSERT INTO erhin_source_artifact(sha256,source_url,evidence_category,size_bytes,retrieved_at,"
               "parser_name,parser_version,schema_version) VALUES (%s,'u',%s,10,now(),'p','1','s')")
        con.execute(ins, (sha, "DERIVED_REPORT"))
        with pytest.raises(psycopg.errors.UniqueViolation):
            con.execute(ins, (sha, "DERIVED_REPORT"))
        con.rollback()
        con.execute(ins, (sha, "DERIVED_REPORT"))
        with pytest.raises(psycopg.errors.CheckViolation):
            con.execute(ins, ("b" * 64, "INVENTED"))
        con.rollback()
        con.execute(ins, (sha, "DERIVED_REPORT"))
        obs = ("INSERT INTO erhin_observation(artifact_sha256,evidence_category,variable,raw_value,special_code,record_key)"
               " VALUES (%s,%s,'snow_depth','-10','NOT_READ',%s)")
        con.execute(obs, (sha, "FIELD_OBSERVATION", "k" * 64))
        with pytest.raises(psycopg.errors.UniqueViolation):
            con.execute(obs, (sha, "FIELD_OBSERVATION", "k" * 64))
        con.rollback()
        # inventory is not an observation
        con.execute(ins, (sha, "DERIVED_REPORT"))
        with pytest.raises(psycopg.errors.CheckViolation):
            con.execute(obs, (sha, "CARTOGRAPHIC_INVENTORY", "z" * 64))
        con.rollback()
        # rollback then re-upgrade
        con.execute((ROOT / "database/rollbacks" / f"{VERSION}.down.sql").read_text())
        con.commit()
        left = {r[0] for r in con.execute("SELECT tablename FROM pg_tables WHERE schemaname='public'")}
        assert not TABLES & left
        assert VERSION in migrate.apply_migrations(con)
        con.close()
    finally:
        admin.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name)))
        admin.close()
