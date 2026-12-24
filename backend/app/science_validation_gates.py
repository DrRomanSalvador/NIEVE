"""Evidence gate for declaring a NIEVE prediction target scientifically validated.

This module does not calculate forecast skill. It only refuses promotion unless
independent, reproducible evidence and positive out-of-sample skill are supplied.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any, Mapping

_APP_ROOT = Path(__file__).resolve().parents[1]
_REPO_ROOT = Path(__file__).resolve().parents[2]
_PLAN_RELATIVE_PATH = Path("data") / "SCIENCE_VALIDATION_PLAN.json"


def _default_plan_path() -> Path:
    """Resolve the same plan in both the source tree and the /app Docker image."""
    candidates = (_APP_ROOT / _PLAN_RELATIVE_PATH, _REPO_ROOT / _PLAN_RELATIVE_PATH)
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return candidates[0]
_SHA256 = re.compile(r"^[0-9a-f]{64}$")


def load_science_plan(path: str | Path | None = None) -> dict[str, Any]:
    plan_path = Path(path) if path is not None else _default_plan_path()
    with plan_path.open("r", encoding="utf-8") as handle:
        plan = json.load(handle)
    if plan.get("schema_version") != "1.0" or not isinstance(plan.get("targets"), dict):
        raise ValueError("science_validation_plan_schema_invalid")
    return plan


def _is_finite_numeric(value: Any) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(float(value))
    except (OverflowError, ValueError):
        return False


def assess_target(
    target_id: str,
    evidence: Mapping[str, Any] | None,
    *,
    plan: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Return VALIDATED_FOR_SCOPE only when every predeclared evidence gate passes."""
    selected_plan = plan if plan is not None else load_science_plan()
    targets = selected_plan.get("targets", {})
    if target_id not in targets:
        raise KeyError(f"unknown_science_target:{target_id}")
    spec = targets[target_id]
    supplied = evidence if isinstance(evidence, Mapping) else {}
    blockers: list[str] = []

    for key in spec.get("required_evidence", []):
        if supplied.get(key) is not True:
            blockers.append(f"evidence_missing_or_false:{key}")

    metadata_fields = ("dataset_sha256", "evidence_manifest_sha256", "model_version",
                       "code_commit", "evaluation_period")
    for field in metadata_fields:
        value = supplied.get(field)
        if not isinstance(value, str) or not value.strip():
            blockers.append(f"metadata_missing:{field}")
    for field in ("dataset_sha256", "evidence_manifest_sha256"):
        value = supplied.get(field)
        if not isinstance(value, str) or not _SHA256.fullmatch(value):
            blockers.append(f"metadata_invalid_sha256:{field}")
    code_commit = supplied.get("code_commit")
    if not isinstance(code_commit, str) or not re.fullmatch(r"[0-9a-f]{40}", code_commit):
        blockers.append("metadata_invalid:code_commit")

    sample_size = supplied.get("sample_size")
    if isinstance(sample_size, bool) or not isinstance(sample_size, int) or sample_size <= 0:
        blockers.append("sample_size_not_positive_integer")

    skill = supplied.get("primary_skill_vs_baseline")
    expected_metric = spec.get("primary_skill_metric")
    if not isinstance(skill, Mapping):
        blockers.append("primary_skill_vs_baseline_missing")
    else:
        if skill.get("metric") != expected_metric:
            blockers.append(f"primary_skill_metric_mismatch:expected_{expected_metric}")
        for key in ("value", "ci95_lower"):
            value = skill.get(key)
            if not _is_finite_numeric(value):
                blockers.append(f"primary_skill_{key}_invalid")
        if _is_finite_numeric(skill.get("value")) and float(skill["value"]) <= 0:
            blockers.append("primary_skill_not_positive")
        if _is_finite_numeric(skill.get("ci95_lower")) and float(skill["ci95_lower"]) <= 0:
            blockers.append("skill_ci95_lower_not_above_zero")

    if target_id in {"extreme_snowfall", "avalanche_activity", "stratospheric_regime"}:
        event_counts = {}
        for field in ("positive_cases", "negative_cases"):
            value = supplied.get(field)
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                blockers.append(f"event_class_count_not_positive_integer:{field}")
            else:
                event_counts[field] = value
        if (len(event_counts) == 2 and isinstance(sample_size, int)
                and not isinstance(sample_size, bool)
                and sum(event_counts.values()) > sample_size):
            blockers.append("event_class_counts_exceed_sample_size")

    return {
        "target": target_id,
        "status": "VALIDATED_FOR_SCOPE" if not blockers else "NOT_VALIDATED",
        "blockers": blockers,
        "primary_metric_required": expected_metric,
        "scope": spec.get("scope"),
    }


def assess_all_targets(
    evidence_by_target: Mapping[str, Mapping[str, Any] | None],
    *,
    plan: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    selected_plan = plan if plan is not None else load_science_plan()
    results = {
        target_id: assess_target(target_id, evidence_by_target.get(target_id), plan=selected_plan)
        for target_id in selected_plan.get("targets", {})
    }
    return {
        "release_status": "SCIENTIFICALLY_VALIDATED"
        if results and all(item["status"] == "VALIDATED_FOR_SCOPE" for item in results.values())
        else "NOT_SCIENTIFICALLY_VALIDATED",
        "targets": results,
    }


if __name__ == "__main__":
    print(json.dumps(assess_all_targets({}), indent=2, ensure_ascii=False))
