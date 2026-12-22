"""Ingest semantics: codes preserved, conflicts kept, idempotent, local-only DB, isolated DB test."""
import hashlib
import json
import os
import uuid
from pathlib import Path

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo

from app import erhin_historical_acquisition as acq
from app import erhin_historical_ingest as ing
from app import migrate

ROOT = Path(__file__).resolve().parents[2]
FIELD = ROOT / "data/erhin_field_campaign_2013_2014.json"


def _apply_base_schema(con):
    """Start isolated migration tests from the same base schema as the app."""
    con.execute((ROOT / "database/init.sql").read_text(encoding="utf-8"), prepare=False)
    con.commit()


payload = json.loads(FIELD.read_text())


def test_remote_database_refused_by_default():
    with pytest.raises(PermissionError):
        ing.assert_local("postgresql://u:p@db.example.railway.internal/x")
    ing.assert_local("postgresql://u:p@localhost/x")


def test_rows_preserve_codes_conflicts_and_do_not_convert_density():
    rows = ing.field_observation_rows(payload)
    depth = [r for r in rows if r["variable"] == "snow_depth"]
    assert len(depth) == 44
    unread = [r for r in depth if r["special_code"] == "-10"]
    assert len(unread) == 6 and all(r["value_normalised"] is None and r["raw_value"] == "-10" for r in unread)
    assert sum(1 for r in depth if r["conflict"]) >= 1
    assert any(len(r["variants"]) == 2 for r in depth)
    dens = [r for r in rows if r["variable"] == "relative_density"]
    assert dens and all("unverified" in r["unit_normalised"] for r in dens)
    assert len({r["key"] for r in rows}) == len(rows)


@pytest.mark.integration
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="isolated PostgreSQL DATABASE_URL required")
def test_load_is_idempotent_in_isolated_db():
    base = os.environ["DATABASE_URL"]
    admin = psycopg.connect(base, autocommit=True)
    if not admin.execute("SELECT EXISTS (SELECT 1 FROM pg_available_extensions WHERE name = 'postgis')").fetchone()[0]:
        admin.close()
        pytest.skip("PostGIS extension is required; run in the PostGIS integration job")
    name = "erhin_ing_" + uuid.uuid4().hex[:10]
    params = conninfo_to_dict(base)
    params["dbname"] = name
    admin.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(sql.Identifier(name)))
    try:
        con = psycopg.connect(make_conninfo(**params))
        con.execute("CREATE EXTENSION IF NOT EXISTS postgis")
        con.commit()
        _apply_base_schema(con)
        migrate.apply_migrations(con)
        entries = [
            acq.manifest_entry(url="https://www.miteco.gob.es/a/Informesnivales20250114.zip", status="ACQUIRED",
                               retrieved_at="2026-12-17T00:00:00Z", payload=b"zip-bytes", parse_summary={"kind": "zip"}),
            acq.manifest_entry(url="https://gis.miteco.gob.es/x", status="BLOCKED", retrieved_at="2026-12-17T00:00:00Z",
                               blocker="ROBOTS_UNVERIFIED: ConnectError"),
        ]
        manifest = {"entries": entries}
        raw = FIELD.read_bytes()
        args = dict(field_size=len(raw), field_retrieved_at="2026-12-17T00:00:00Z")
        sha = hashlib.sha256(raw).hexdigest()
        first = ing.load(con, manifest, payload, sha, **args)
        assert first["artifacts"] == 2 and first["attempts"] == 1 and first["observations"] >= 44
        second = ing.load(con, manifest, payload, sha, **args)
        assert second == {"artifacts": 0, "attempts": 0, "observations": 0}
        n = con.execute("SELECT count(*) FROM erhin_observation WHERE special_code='-10'").fetchone()[0]
        assert n == 6
        con.close()
    finally:
        admin.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name)))
        admin.close()
