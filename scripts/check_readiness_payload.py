#!/usr/bin/env python3
"""Informational coherence check for captured production health JSON."""
from __future__ import annotations
import json
import sys
from pathlib import Path

ALLOWED = {"not_checked", "ready", "no_postgis_available", "postgis_not_enabled", "schema_missing", "connection_error"}

def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))

def main():
    if len(sys.argv) != 4:
        print("usage: check_readiness_payload.py api-health.json health.json ready.json")
        return 0
    api, alias, ready = (load(item) for item in sys.argv[1:])
    a, b = api.get("persistence", {}), alias.get("persistence", {})
    r = ready.get("persistence") or ready.get("detail", {}).get("persistence", {})
    required = ("state", "mode", "schema_ready", "missing_tables", "postgis_version", "auto_init")
    issues = []
    for label, p in (("api_health", a), ("health", b), ("ready", r)):
        for field in required:
            if field not in p:
                issues.append(f"{label}: missing canonical field {field}")
    for label, p in (("api_health", a), ("health", b)):
        state = p.get("state")
        if state not in ALLOWED:
            issues.append(f"{label}: unknown state {state!r}")
        if p.get("schema_ready") is not (state == "ready"):
            issues.append(f"{label}: schema_ready contradicts state")
        if state == "ready" and "missing_tables" in p and p["missing_tables"] != []:
            issues.append(f"{label}: ready with non-empty missing_tables")
        if state == "schema_missing" and p.get("schema_ready") is not False:
            issues.append(f"{label}: schema_missing must have schema_ready=false")
        expected_mode = "waiting_for_postgis" if state == "not_checked" else state
        if p.get("mode") != expected_mode:
            issues.append(f"{label}: mode contradicts state")
        if "postgresql://" in json.dumps(p):
            issues.append(f"{label}: possible connection string in response")
    if a.get("state") != b.get("state") or a.get("schema_ready") != b.get("schema_ready"):
        issues.append("health aliases disagree")
    if ready.get("status") == "ready":
        if r.get("state") != "ready" or r.get("schema_ready") is not True or r.get("missing_tables") != []:
            issues.append("ready endpoint has inconsistent schema fields")
    if issues:
        print("READINESS_COHERENCE=INCOHERENT (informational)")
        for item in issues:
            print(f"- {item}")
    else:
        print("READINESS_COHERENCE=COHERENT")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
