"""Read-only public source catalogue with strict provenance semantics."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

_DEFAULT_REGISTRY = Path(__file__).resolve().parents[2] / "data" / "SOURCES_REGISTRY.json"
REGISTRY_PATH = Path(os.getenv("PUBLIC_SOURCE_REGISTRY", str(_DEFAULT_REGISTRY)))
REQUIRED_FIELDS = {"id", "name", "owner", "class", "url", "coverage", "access", "resolution", "cadence", "license_status", "commercial_use", "status", "limits"}


def load_public_source_catalog() -> dict[str, Any]:
    """Load and validate the checked-in public source registry; performs no network I/O."""
    try:
        payload = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError("public_source_registry_unavailable_or_invalid") from exc
    if not isinstance(payload, dict) or payload.get("schema_version") != "1.0":
        raise RuntimeError("public_source_registry_schema_version_invalid")
    sources = payload.get("sources")
    if not isinstance(sources, list) or not sources:
        raise RuntimeError("public_source_registry_sources_missing")
    seen: set[str] = set()
    for source in sources:
        if not isinstance(source, dict) or not REQUIRED_FIELDS.issubset(source):
            raise RuntimeError("public_source_registry_required_fields_missing")
        source_id = source["id"]
        if not isinstance(source_id, str) or not source_id or source_id in seen:
            raise RuntimeError("public_source_registry_duplicate_or_invalid_id")
        seen.add(source_id)
        if source["status"] not in {"DISCOVERED", "LISTA_SIN_CLAVE", "TERMS_REVIEW", "TECHNICAL_PROBE", "SCHEMA_VALIDATED", "VALUE_REVIEW", "ACTIVE", "REJECTED"}:
            raise RuntimeError("public_source_registry_invalid_status")
        if not isinstance(source["limits"], list) or not source["limits"]:
            raise RuntimeError("public_source_registry_limits_required")
    return payload


def public_source_summary(payload: dict[str, Any]) -> dict[str, Any]:
    sources = payload["sources"]
    counts: dict[str, int] = {}
    for source in sources:
        counts[source["status"]] = counts.get(source["status"], 0) + 1
    return {
        "schema_version": payload["schema_version"],
        "updated_at_utc": payload.get("updated_at_utc"),
        "total_sources": len(sources),
        "status_counts": counts,
        "sources": sources,
        "policy": payload.get("policy", {}),
        "notice": "Public availability does not itself establish commercial reuse rights, complete coverage, or scientific suitability.",
    }
