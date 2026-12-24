"""Machine-enforced separation of source integration, runtime evidence and scientific validity.

Run from backend with:
    python -m app.scientific_readiness --output ../artifacts/scientific-readiness.json

This audit is deliberately conservative. Registry entries, HTTP 200 responses, fixtures,
modelled products and adapter presence never count as independent validation evidence.
"""
from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import psycopg
from psycopg import sql

APP_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[2]
ROOT = APP_ROOT if (APP_ROOT / "docs").is_dir() else REPO_ROOT
PLAN_PATH = ROOT / "docs" / "agent" / "SCIENTIFIC_EXECUTION_PLAN.json"
BACKTEST_PATH = ROOT / "docs" / "validation" / "independent_backtest" / "artifacts" / "independent_backtest_report.json"

TABLES = (
    "resort", "piste", "nwp_forecast_run", "nwp_forecast_value",
    "normalized_observation", "weather_snapshot", "piste_prediction",
    "stratospheric_forecast_run", "stratospheric_forecast_value",
    "continuous_feed_snapshots",
)
SOURCE_LABELS = {
    "metno_locationforecast_formigal": "MET Norway Formigal",
    "metno_locationforecast_panticosa": "MET Norway Panticosa",
    "ecmwf_open_data": "ECMWF Open Data",
    "aemet_mountain_forecast": "AEMET mountain forecast",
    "aemet_station_observations": "AEMET station observations",
    "aemet_daily_history": "AEMET daily history",
    "saih_telenivometers": "CHE-SAIH telenivometers",
    "che_erhin_weekly": "CHE/ERHIN weekly reports",
    "aragon_avalanche_bulletin": "Aragón avalanche bulletin",
    "aramon_snow_report": "Aramón public snow report",
    "icearagon_services": "ICE Aragón services",
    "noaa_gfs_stratosphere_10hpa": "NOAA GFS 10 hPa",
    "noaa_cpc_daily_teleconnections": "NOAA CPC AO/NAO/PNA",
}


def _read_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def _json_object(value: Any) -> dict:
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


def collect_database_snapshot(dsn: str) -> dict:
    """Read-only database inventory; no schema changes or data mutations."""
    with psycopg.connect(dsn, connect_timeout=5) as conn:
        counts = {}
        for table in TABLES:
            exists = conn.execute("SELECT to_regclass(%s)", (f"public.{table}",)).fetchone()[0]
            if exists is None:
                counts[table] = None
                continue
            query = sql.SQL("SELECT COUNT(*) FROM {}").format(sql.Identifier("public", table))
            counts[table] = int(conn.execute(query).fetchone()[0])

        feeds = []
        if counts["continuous_feed_snapshots"] is not None:
            rows = conn.execute(
                """SELECT source, status, fetched_at, last_success_at, extra_json,
                          payload_json, last_success_payload_json
                   FROM continuous_feed_snapshots ORDER BY source"""
            ).fetchall()
            for source, status, fetched, last_success, extra, payload, last_payload in rows:
                feeds.append({
                    "source": source, "status": status,
                    "fetched_at": fetched.isoformat() if fetched else None,
                    "last_success_at": last_success.isoformat() if last_success else None,
                    "extra_json": _json_object(extra),
                    "payload_json": _json_object(payload),
                    "last_success_payload_json": _json_object(last_payload),
                })

        model_runs = []
        if counts["nwp_forecast_run"] is not None:
            rows = conn.execute(
                """SELECT model_id, source_id, COUNT(*), MAX(run_issued_at)
                   FROM nwp_forecast_run GROUP BY model_id, source_id ORDER BY model_id"""
            ).fetchall()
            model_runs = [
                {"model_id": model, "source_id": source, "runs": int(n),
                 "latest_run": latest.isoformat() if latest else None}
                for model, source, n, latest in rows
            ]
    return {"table_counts": counts, "continuous_feeds": feeds, "nwp_runs_by_model": model_runs}


def _source_runtime(feed: dict | None) -> dict:
    if not feed:
        return {"runtime_state": "NO_RUNTIME_RECORD", "runtime_verified": False}
    extra = _json_object(feed.get("extra_json"))
    payload = _json_object(feed.get("payload_json"))
    last_payload = _json_object(feed.get("last_success_payload_json"))
    evidence_payload = payload or last_payload
    metadata = _json_object(evidence_payload.get("metadata"))
    digest = (
        extra.get("payload_sha256") or extra.get("raw_sha256")
        or evidence_payload.get("payload_sha256") or evidence_payload.get("raw_sha256")
        or metadata.get("payload_sha256") or metadata.get("snapshot_sha256")
    )
    index_payloads = _json_object(evidence_payload.get("indices"))
    index_hashes = {
        name: item.get("payload_sha256")
        for name, item in index_payloads.items() if isinstance(item, dict)
    }
    cpc_archive_provenance = (
        set(index_payloads) == {"AO", "NAO", "PNA"}
        and set(index_hashes) == {"AO", "NAO", "PNA"}
        and all(isinstance(value, str) and len(value) == 64 for value in index_hashes.values())
        and all(isinstance(item.get("values"), list) and item.get("count") == len(item["values"])
                for item in index_payloads.values() if isinstance(item, dict))
    )
    durable = bool(feed.get("last_success_at") and evidence_payload)
    provenance = bool(durable and (
        (isinstance(digest, str) and len(digest) == 64) or cpc_archive_provenance
    ))
    status = str(feed.get("status") or "UNKNOWN").upper()
    return {
        "runtime_state": status,
        "fetched_at": feed.get("fetched_at"),
        "last_success_at": feed.get("last_success_at"),
        "payload_sha256_present": bool(digest) or cpc_archive_provenance,
        "durable_payload_present": durable,
        "runtime_verified": bool(provenance and status in {"ONLINE", "DEGRADED", "NO_NEW_SCENE"}),
        "extra": extra,
    }


def _gate(status: str, reason: str, evidence: dict | None = None) -> dict:
    return {"status": status, "reason": reason, "evidence": evidence or {}}


def build_readiness_report(plan: dict, runtime: dict, backtest: dict) -> dict:
    feeds = {row.get("source"): row for row in runtime.get("continuous_feeds", [])}
    source_report = {}
    for item in plan.get("source_inventory", []):
        keys = item.get("runtime_keys", [])
        observations = {key: _source_runtime(feeds.get(key)) for key in keys}
        source_report[item["id"]] = {
            "implementation": item.get("implementation", "UNKNOWN"),
            "runtime": observations,
            "scientific_status": "NOT_VALIDATED",
            "scientific_role": item.get("scientific_role"),
        }

    counts = runtime.get("table_counts", {})
    nwp_runs = sum(int(row.get("runs", 0)) for row in runtime.get("nwp_runs_by_model", []))
    nwp_values = int(counts.get("nwp_forecast_value") or 0)
    observations = int(counts.get("normalized_observation") or 0)
    strato_runs = int(counts.get("stratospheric_forecast_run") or 0)
    strato_values = int(counts.get("stratospheric_forecast_value") or 0)

    result = backtest.get("result") or {}
    n_pairs = int(result.get("n_pairs") or 0)
    min_pairs = int(backtest.get("min_pairs") or 30)
    states = backtest.get("states") or {}
    provenance_ok = bool((backtest.get("provenance") or {}).get("ok", False))
    backtest_ready = n_pairs >= min_pairs and provenance_ok
    feed_by_id = {row.get("source"): row for row in runtime.get("continuous_feeds", [])}
    cpc = feed_by_id.get("noaa_cpc_daily_teleconnections")
    aragon = feed_by_id.get("aragon_avalanche_bulletin")
    aragon_extra = _json_object((aragon or {}).get("extra_json"))
    aragon_payload = _json_object((aragon or {}).get("payload_json"))

    gates = {
        "METEOROLOGY_FORECAST_INGESTION": _gate(
            "PARTIAL" if nwp_runs > 0 and nwp_values > 0 else "BLOCKED",
            "Forecast runs and values exist, but independent station pairing and full variable/ensemble coverage remain unproven."
            if nwp_runs > 0 and nwp_values > 0 else "No persisted numerical forecast archive is available.",
            {"nwp_runs": nwp_runs, "nwp_values": nwp_values},
        ),
        "INDEPENDENT_METEOROLOGICAL_OBSERVATIONS": _gate(
            "PARTIAL" if observations > 0 else "BLOCKED",
            "Normalized observations exist; station metadata, QC and matched forecast coverage still require audit."
            if observations > 0 else "normalized_observation is empty; AEMET station observations are unavailable in the latest evidence.",
            {"normalized_observations": observations},
        ),
        "AVALANCHE_BULLETIN_ACQUISITION": _gate(
            "PARTIAL" if str(aragon_payload.get("bulletin_count", aragon_extra.get("bulletin_count", 0))).isdigit()
            and int(aragon_payload.get("bulletin_count", aragon_extra.get("bulletin_count", 0))) > 0 else "BLOCKED",
            "A regional CAAML bulletin payload is persisted; this is not an event inventory or piste-level danger label."
            if int(aragon_payload.get("bulletin_count", aragon_extra.get("bulletin_count", 0)) or 0) > 0
            else f"Latest bulletin acquisition is {str((aragon or {}).get('status', 'NO_RECORD'))}; no parsed bulletin count is available.",
            {"source_status": (aragon or {}).get("status"), "bulletin_count": aragon_extra.get("bulletin_count", 0)},
        ),
        "STRATOSPHERIC_FORECAST_ARCHIVE": _gate(
            "PARTIAL" if strato_runs > 0 and strato_values > 0 else "BLOCKED",
            "Global stratospheric diagnostics are persisted; formal SSW detection and regional linkage are still unvalidated."
            if strato_runs > 0 and strato_values > 0 else "No verified NOAA GFS 10 hPa run or value is persisted.",
            {"runs": strato_runs, "values": strato_values},
        ),
        "TROPOSPHERIC_TELECONNECTION_ARCHIVE": _gate(
            "PARTIAL" if cpc and cpc.get("last_success_at") else "BLOCKED",
            "Daily CPC covariates are persisted; their incremental predictive value still requires hindcasts."
            if cpc and cpc.get("last_success_at") else "PR #302 added a fetch/parser and scheduled continuous ingestion with durable JSONB snapshot persistence; the latest live database status still needs a successful runtime read.",
            {"runtime_record": bool(cpc), "last_success_at": (cpc or {}).get("last_success_at")},
        ),
        "PAIRED_PRECALIBRATION_BACKTEST": _gate(
            "READY_FOR_SCORING" if backtest_ready else "BLOCKED",
            "Minimum paired sample and provenance checks are satisfied."
            if backtest_ready else f"Backtest is {result.get('status', 'UNKNOWN')} with N={n_pairs}; required N={min_pairs}, provenance_ok={provenance_ok}.",
            {"n_pairs": n_pairs, "minimum_pairs": min_pairs, "provenance_ok": provenance_ok},
        ),
        "CALIBRATION": _gate(
            "ACHIEVED" if states.get("CALIBRATED", {}).get("achieved") else "BLOCKED",
            states.get("CALIBRATED", {}).get("reason", "No verified calibration artifact."),
        ),
        "SEALED_OUT_OF_SAMPLE": _gate(
            "ACHIEVED" if states.get("SEALED_OOS_EVALUATED", {}).get("achieved") else "BLOCKED",
            states.get("SEALED_OOS_EVALUATED", {}).get("reason", "No sealed holdout artifact."),
        ),
        "VALIDATED_FOR_DECLARED_SCOPE": _gate(
            "ACHIEVED" if states.get("VALIDATED_FOR_SCOPE", {}).get("achieved") else "BLOCKED",
            states.get("VALIDATED_FOR_SCOPE", {}).get("reason", "No independent scope validation artifact."),
        ),
        "AVALANCHE_PREDICTION": _gate(
            "BLOCKED",
            "No verified local avalanche event/control inventory, terrain exposure dataset or archived pre-event forecast/observations are available. A regional bulletin alone cannot train or validate event prediction.",
            {"official_bulletin_status": (aragon or {}).get("status"), "event_inventory_rows": 0},
        ),
        "EXTREME_SNOWFALL_PREDICTION": _gate(
            "BLOCKED",
            "No verified event-labelled hindcast set, corrected solid-precipitation observations and independent snow accumulation/SWE series are registered as evaluation evidence.",
            {"event_archive_rows": 0, "independent_snow_observation_rows": 0},
        ),
        "STRATOSPHERE_TO_PYRENEES_LINKAGE": _gate(
            "BLOCKED",
            "No verified 10 hPa forecast archive or CPC daily-index archive is persisted; no lagged out-of-sample regional linkage test exists.",
            {"stratospheric_runs": strato_runs, "cpc_runtime_record": bool(cpc)},
        ),
    }
    validated = backtest_ready and observations > 0 and nwp_values > 0 and all(gates[key]["status"] == "ACHIEVED" for key in (
        "CALIBRATION", "SEALED_OUT_OF_SAMPLE", "VALIDATED_FOR_DECLARED_SCOPE"
    ))
    return {
        "schema_version": "1.0",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "project": "NIEVE",
        "overall_status": "SCIENTIFICALLY_VALIDATED" if validated else "SCIENTIFIC_VALIDATION_BLOCKED",
        "database_counts": counts,
        "nwp_runs_by_model": runtime.get("nwp_runs_by_model", []),
        "sources": source_report,
        "gates": gates,
        "backtest": {"status": result.get("status", "UNKNOWN"), "n_pairs": n_pairs,
                     "minimum_pairs": min_pairs, "provenance_ok": provenance_ok},
        "rules": {
            "registry_presence_is_not_runtime_evidence": True,
            "adapter_presence_is_not_runtime_evidence": True,
            "forecast_data_is_not_observation_ground_truth": True,
            "regional_avalanche_bulletin_is_not_an_event_label": True,
            "stratospheric_or_teleconnection_indices_are_not_deterministic_snowfall_predictions": True,
            "missing_values_are_not_zero": True,
            "synthetic_data_is_not_validation": True,
        },
        "next_actions": [task for task in plan.get("work_queue", []) if not task.get("done")],
    }


def run_audit(dsn: str | None = None) -> dict:
    plan = _read_json(PLAN_PATH, {})
    backtest = _read_json(BACKTEST_PATH, {})
    if not plan:
        raise RuntimeError("scientific_execution_plan_missing_or_invalid")
    if not dsn:
        dsn = os.getenv("DATABASE_URL")
    if not dsn:
        raise RuntimeError("DATABASE_URL is required for a live scientific-readiness audit")
    runtime = collect_database_snapshot(dsn)
    return build_readiness_report(plan, runtime, backtest)


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit NIEVE's scientific evidence gates.")
    parser.add_argument("--output", help="Write JSON report to this path; stdout if omitted.")
    args = parser.parse_args()
    report = run_audit()
    rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        destination = Path(args.output)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")
    return 0 if report["overall_status"] == "SCIENTIFICALLY_VALIDATED" else 2


if __name__ == "__main__":
    raise SystemExit(main())
