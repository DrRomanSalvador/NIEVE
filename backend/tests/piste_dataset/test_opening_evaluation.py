import pytest

from scripts.piste_dataset.opening_evaluation import evaluate_opening_probabilities


def _records():
    rows = []
    for i in range(30):
        opened = i % 2 == 0
        rows.append({
            "piste_id": f"for-{i % 10:03d}",
            "resort": "Formigal",
            "issue_time": "2026-01-01T06:00:00Z",
            "target_time": "2026-01-01T09:00:00Z",
            "horizon_hours": 3,
            "probability_open": 0.8 if opened else 0.2,
            "label": "OPEN" if opened else "CLOSED",
        })
    # Distinct issue/target times are required for unique piste/time keys.
    for i, row in enumerate(rows):
        day = i + 1
        row["issue_time"] = f"2026-01-{day:02d}T06:00:00Z"
        row["target_time"] = f"2026-01-{day:02d}T09:00:00Z"
    return rows


def test_requires_sealed_out_of_sample_attestation():
    result = evaluate_opening_probabilities(
        _records(), sealed_oos=False, expected_horizon_hours=3
    )
    assert result["status"] == "BLOCKED"
    assert result["reason"] == "SEALED_OOS_NOT_ATTESTED"


def test_scores_binary_operator_labels_and_reports_clustered_uncertainty():
    result = evaluate_opening_probabilities(
        _records(), sealed_oos=True, expected_horizon_hours=3,
        bootstrap_replicates=100,
    )
    assert result["status"] == "SCORED_SEALED_OOS"
    assert result["metrics"]["n"] == 30
    assert result["metrics"]["brier_score"] == pytest.approx(0.04)
    assert result["metrics"]["roc_auc"] == 1.0
    assert result["brier_score_cluster_bootstrap_ci"]["method"] == "piste_cluster_percentile_bootstrap"


def test_refuses_partial_labels_and_wrong_horizon():
    rows = _records()
    rows[0]["label"] = "PARTIAL"
    rows[1]["horizon_hours"] = 6
    result = evaluate_opening_probabilities(
        rows, sealed_oos=True, expected_horizon_hours=3,
        bootstrap_replicates=0,
    )
    assert result["n"] == 28
    assert result["n_rejected"] == 2


def test_returns_no_evaluable_for_single_class_holdout():
    rows = _records()
    for row in rows:
        row["label"] = "OPEN"
    result = evaluate_opening_probabilities(
        rows, sealed_oos=True, expected_horizon_hours=3,
        bootstrap_replicates=0,
    )
    assert result["status"] == "NO_EVALUABLE"
    assert result["reason"] == "SINGLE_CLASS_HOLDOUT"
