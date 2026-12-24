from __future__ import annotations

import copy

import pytest

from app import science_validation_gates
from app.science_validation_gates import assess_target, load_science_plan


def _passing_evidence(metric: str) -> dict:
    return {
        "independent_observations": True,
        "paired_forecast_archive": True,
        "verified_event_labels": True,
        "independent_reanalysis": True,
        "target_definition_frozen": True,
        "chronological_oos": True,
        "sealed_holdout": True,
        "leakage_audit_passed": True,
        "baseline_comparison": True,
        "calibration_assessed": True,
        "uncertainty_quantified": True,
        "power_analysis_passed": True,
        "source_rights_cleared": True,
        "reproducible_manifest": True,
        "independent_review": True,
        "dataset_sha256": "a" * 64,
        "evidence_manifest_sha256": "b" * 64,
        "model_version": "test-model-1",
        "code_commit": "c" * 40,
        "evaluation_period": "2020-2025 sealed temporal holdout",
        "sample_size": 500,
        "positive_cases": 100,
        "negative_cases": 400,
        "primary_skill_vs_baseline": {
            "metric": metric,
            "value": 0.12,
            "ci95_lower": 0.03,
        },
    }


def test_plan_loads_and_all_targets_start_not_validated():
    plan = load_science_plan()
    assert set(plan["targets"]) == {
        "extreme_snowfall", "snowpack_state", "avalanche_activity", "stratospheric_regime"
    }
    assert all(item["current_status"] == "NOT_VALIDATED" for item in plan["targets"].values())


@pytest.mark.parametrize("target_id,metric", [
    ("extreme_snowfall", "CRPSS"),
    ("snowpack_state", "CRPSS"),
    ("avalanche_activity", "BSS"),
    ("stratospheric_regime", "BSS"),
])
def test_target_passes_only_with_complete_evidence_and_positive_skill(target_id, metric):
    result = assess_target(target_id, _passing_evidence(metric))
    assert result["status"] == "VALIDATED_FOR_SCOPE"
    assert result["blockers"] == []


def test_missing_observations_never_passes_gate():
    evidence = _passing_evidence("BSS")
    evidence["independent_observations"] = False
    result = assess_target("avalanche_activity", evidence)
    assert result["status"] == "NOT_VALIDATED"
    assert "evidence_missing_or_false:independent_observations" in result["blockers"]


def test_positive_point_skill_with_ci_crossing_zero_does_not_pass():
    evidence = _passing_evidence("CRPSS")
    evidence["primary_skill_vs_baseline"]["ci95_lower"] = -0.02
    result = assess_target("extreme_snowfall", evidence)
    assert result["status"] == "NOT_VALIDATED"
    assert "skill_ci95_lower_not_above_zero" in result["blockers"]


def test_wrong_metric_or_invalid_hash_does_not_pass():
    evidence = _passing_evidence("BSS")
    evidence["primary_skill_vs_baseline"]["metric"] = "MAE"
    evidence["dataset_sha256"] = "not-a-hash"
    result = assess_target("avalanche_activity", evidence)
    assert result["status"] == "NOT_VALIDATED"
    assert "primary_skill_metric_mismatch:expected_BSS" in result["blockers"]
    assert "metadata_invalid_sha256:dataset_sha256" in result["blockers"]


def test_unknown_target_is_rejected():
    with pytest.raises(KeyError, match="unknown_science_target"):
        assess_target("piste_safety", {})


def test_rare_event_targets_require_both_positive_and_negative_cases():
    evidence = _passing_evidence("BSS")
    evidence["positive_cases"] = 0
    evidence["negative_cases"] = 100
    result = assess_target("avalanche_activity", evidence)
    assert result["status"] == "NOT_VALIDATED"
    assert "event_class_count_not_positive_integer:positive_cases" in result["blockers"]


def test_snowpack_continuous_target_does_not_require_binary_event_counts():
    evidence = _passing_evidence("CRPSS")
    result = assess_target("snowpack_state", evidence)
    assert result["status"] == "VALIDATED_FOR_SCOPE"


def test_invalid_extreme_numeric_metric_does_not_crash_or_pass():
    evidence = _passing_evidence("BSS")
    evidence["primary_skill_vs_baseline"]["value"] = 10 ** 10000
    result = assess_target("avalanche_activity", evidence)
    assert result["status"] == "NOT_VALIDATED"
    assert "primary_skill_value_invalid" in result["blockers"]


def test_event_class_counts_cannot_exceed_sample_size():
    evidence = _passing_evidence("BSS")
    evidence["positive_cases"] = 400
    evidence["negative_cases"] = 400
    evidence["sample_size"] = 500
    result = assess_target("avalanche_activity", evidence)
    assert result["status"] == "NOT_VALIDATED"
    assert "event_class_counts_exceed_sample_size" in result["blockers"]



def test_default_plan_path_resolves_docker_runtime_data(monkeypatch, tmp_path):
    app_root = tmp_path / "app"
    repo_root = tmp_path / "repo"
    runtime_plan = app_root / "data" / "SCIENCE_VALIDATION_PLAN.json"
    runtime_plan.parent.mkdir(parents=True)
    runtime_plan.write_text('{"schema_version":"1.0","targets":{}}', encoding="utf-8")
    (repo_root / "data").mkdir(parents=True)

    monkeypatch.setattr(science_validation_gates, "_APP_ROOT", app_root)
    monkeypatch.setattr(science_validation_gates, "_REPO_ROOT", repo_root)

    assert science_validation_gates._default_plan_path() == runtime_plan


def test_default_plan_path_falls_back_to_repository_data(monkeypatch, tmp_path):
    app_root = tmp_path / "repo" / "backend"
    repo_root = tmp_path / "repo"
    repository_plan = repo_root / "data" / "SCIENCE_VALIDATION_PLAN.json"
    repository_plan.parent.mkdir(parents=True)
    repository_plan.write_text('{"schema_version":"1.0","targets":{}}', encoding="utf-8")

    monkeypatch.setattr(science_validation_gates, "_APP_ROOT", app_root)
    monkeypatch.setattr(science_validation_gates, "_REPO_ROOT", repo_root)

    assert science_validation_gates._default_plan_path() == repository_plan
