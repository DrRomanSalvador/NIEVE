"""Idempotent loader: ERHIN acquisition manifest + digitised field campaigns -> PostgreSQL.

No DDL here (tables come from the versioned migration). Re-running inserts nothing new.
Only database hosts on the loopback interface are accepted by default (fail-closed): production
loading needs an explicit, separately gated decision.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from urllib.parse import urlparse

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
FIELD_STATUS_TO_CODE = {"UNREAD": "-10", "NO_SNOW_WITH_SNOW_ABOVE": "-1", "NO_SNOW_AT_STAKE": "0"}


def assert_local(url: str, allow_remote: bool = False) -> None:
    host = urlparse(url).hostname
    if not allow_remote and host not in LOCAL_HOSTS:
        raise PermissionError("refusing to write to a non-local database without explicit allow_remote")


def record_key(*parts) -> str:
    return hashlib.sha256("\x1f".join("" if p is None else str(p) for p in parts).encode()).hexdigest()


def field_observation_rows(payload: dict) -> list[dict]:
    """Flatten the digitised campaign JSON without altering values, codes, notes or name variants."""
    rows = []
    for campaign in payload["campaigns"]:
        for obs in campaign["observations"]:
            status = obs.get("observation_status")
            raw = obs.get("source_value_cm", obs.get("snow_depth_cm"))
            rows.append({
                "basin": obs["basin"], "station": obs["station_code"],
                "variants": [v for v in (obs.get("station_name"), obs.get("source_name_variant")) if v],
                "conflict": json.dumps(obs["source_conflict"], ensure_ascii=False) if obs.get("source_conflict") else None,
                "variable": "snow_depth", "observed_on": campaign["measured_at"],
                "raw_value": None if raw is None else str(raw),
                "special_code": FIELD_STATUS_TO_CODE.get(status),
                "value_normalised": obs.get("snow_depth_cm") if status == "MEASURED" else None,
                "unit_normalised": "cm", "unit_raw": "cm", "notes": obs.get("source_note"),
                "qc_flag": obs.get("quality_flag") or status, "key": record_key(campaign["campaign_id"], obs["station_code"], "snow_depth"),
            })
            if obs.get("relative_density") is not None:
                # relative density is NOT converted to physical density (no documentary definition)
                rows.append({**rows[-1], "variable": "relative_density", "raw_value": str(obs["relative_density"]),
                             "special_code": None, "value_normalised": obs["relative_density"],
                             "unit_normalised": "relative_density_unitless_unverified", "unit_raw": "g/cm3",
                             "key": record_key(campaign["campaign_id"], obs["station_code"], "relative_density")})
    return rows


def load(connection, manifest: dict, field_payload: dict, field_sha256: str, *, field_size: int, field_retrieved_at: str) -> dict:
    inserted = {"artifacts": 0, "attempts": 0, "observations": 0}
    for e in manifest["entries"]:
        if e["status"] == "ACQUIRED":
            cur = connection.execute(
                "INSERT INTO erhin_source_artifact(sha256,source_url,discovered_from,evidence_category,size_bytes,content_type,"
                "retrieved_at,valid_period_text,licence_json,parser_name,parser_version,schema_version,parse_summary_json) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s,%s,%s,%s::jsonb) ON CONFLICT (sha256) DO NOTHING",
                (e["sha256"], e["source_url"], e["discovered_from"], e["evidence_category"], e["size_bytes"],
                 e["content_type"], e["retrieved_at"], e["period_hint_from_url"], json.dumps(e["licence"]),
                 e["parser"]["name"], e["parser"]["version"], e["schema_version"], json.dumps(e["parse_summary"])))
            inserted["artifacts"] += cur.rowcount
        else:
            cur = connection.execute(
                "INSERT INTO erhin_acquisition_attempt(source_url,status,blocker,attempted_at) VALUES (%s,%s,%s,%s) "
                "ON CONFLICT DO NOTHING", (e["source_url"], e["status"], e["blocker"], e["retrieved_at"]))
            inserted["attempts"] += cur.rowcount
    cur = connection.execute(
        "INSERT INTO erhin_source_artifact(sha256,source_url,evidence_category,size_bytes,retrieved_at,parser_name,parser_version,"
        "schema_version,valid_period_text) VALUES (%s,%s,'FIELD_OBSERVATION',%s,%s,'erhin_field_campaigns','1',%s,'2014-02-22..2014-03-14') "
        "ON CONFLICT (sha256) DO NOTHING",
        (field_sha256, "; ".join(field_payload["source_urls"]), field_size, field_retrieved_at, field_payload["schema_version"]))
    inserted["artifacts"] += cur.rowcount
    for r in field_observation_rows(field_payload):
        cur = connection.execute(
            "INSERT INTO erhin_observation(artifact_sha256,evidence_category,basin,station,station_name_variants,variable,observed_on,"
            "raw_value,special_code,value_normalised,unit_normalised,unit_raw,qc_flag,notes,conflict_group,record_key) "
            "VALUES (%s,'FIELD_OBSERVATION',%s,%s,%s::jsonb,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
            "ON CONFLICT (artifact_sha256, record_key) DO NOTHING",
            (field_sha256, r["basin"], r["station"], json.dumps(r["variants"], ensure_ascii=False), r["variable"], r["observed_on"],
             r["raw_value"], r["special_code"], r["value_normalised"], r["unit_normalised"], r["unit_raw"], r["qc_flag"],
             r["notes"], r["conflict"], r["key"]))
        inserted["observations"] += cur.rowcount
    connection.commit()
    return inserted
