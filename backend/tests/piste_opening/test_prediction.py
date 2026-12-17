from datetime import datetime, timedelta, timezone

import pytest

from app.catalog import PISTES
from app.piste_opening.prediction import (
    CalibratedOpeningArtifact,
    PisteForecastInput,
    predict_piste_opening,
    predict_piste_openings,
)

UTC = timezone.utc
ISSUED = datetime(2026, 12, 17, 9, tzinfo=UTC)
MANIFEST = "a" * 64
REPORT = "b" * 64


def artifact(**overrides):
    values = dict(
        model_version="opening-model-1",
        calibration_version="isotonic-1",
        validation_status="VALIDATED_FOR_SCOPE",
        validated_resorts=("formigal",),
        validated_piste_ids=("for-001",),
        horizon_hours=24,
        holdout_sealed=True,
        dataset_manifest_sha256=MANIFEST,
        validation_report_sha256=REPORT,
        acceptance_criteria_id="OPENING-OOS-v1",
        isotonic_x=(0.0, 0.5, 1.0),
        isotonic_y=(0.05, 0.4, 0.9),
    )
    values.update(overrides)
    return CalibratedOpeningArtifact(**values)


def item(**overrides):
    values = dict(
        piste_id="for-001",
        resort="formigal",
        issued_at=ISSUED,
        valid_at=ISSUED + timedelta(hours=24),
        feature_cutoff_at=ISSUED,
        latest_feature_at=ISSUED - timedelta(minutes=5),
        raw_open_score=0.75,
        source_manifest_sha256="c" * 64,
        feature_status="READY",
    )
    values.update(overrides)
    return PisteForecastInput(**values)


def test_validated_scope_emits_calibrated_open_and_closed_probabilities():
    result = predict_piste_opening(item(), artifact())
    assert result["status"] == "PREDICTION_AVAILABLE"
    assert result["probability_open"] == pytest.approx(0.65)
    assert result["probability_closed"] == pytest.approx(0.35)
    assert result["probability_open"] + result["probability_closed"] == pytest.approx(1.0)


def test_missing_artifact_abstains_instead_of_emitting_fake_probability():
    result = predict_piste_opening(item(), None)
    assert result["status"] == "NOT_EVALUABLE"
    assert result["probability_open"] is None
    assert result["abstention_reason"] == "validated_calibration_artifact_missing"


@pytest.mark.parametrize("status", ["UNCALIBRATED_LOCAL", "CALIBRATED", "IMPLEMENTED"])
def test_artifact_without_validated_for_scope_status_abstains(status):
    result = predict_piste_opening(item(), artifact(validation_status=status))
    assert result["status"] == "NOT_EVALUABLE"
    assert result["probability_open"] is None


def test_unsealed_holdout_abstains():
    result = predict_piste_opening(item(), artifact(holdout_sealed=False))
    assert result["status"] == "NOT_EVALUABLE"
    assert "external_holdout_not_sealed" in result["abstention_reason"]


def test_piste_outside_validated_scope_abstains():
    result = predict_piste_opening(item(piste_id="for-002"), artifact())
    assert result["status"] == "NOT_EVALUABLE"
    assert result["abstention_reason"] == "piste_or_resort_outside_validated_scope"


def test_resort_outside_validated_scope_abstains():
    result = predict_piste_opening(item(resort="panticosa"), artifact())
    assert result["status"] == "NOT_EVALUABLE"


def test_horizon_outside_validated_scope_abstains():
    result = predict_piste_opening(item(valid_at=ISSUED + timedelta(hours=48)), artifact())
    assert result["status"] == "NOT_EVALUABLE"
    assert result["abstention_reason"] == "forecast_horizon_outside_validated_scope"


def test_feature_after_issue_time_is_rejected_as_temporal_leakage():
    result = predict_piste_opening(item(latest_feature_at=ISSUED + timedelta(seconds=1)), artifact())
    assert result["status"] == "NOT_EVALUABLE"
    assert result["abstention_reason"] == "temporal_leakage_feature_after_issue_time"


def test_naive_timestamp_is_rejected():
    result = predict_piste_opening(item(issued_at=datetime(2026, 12, 17, 9)), artifact())
    assert result["status"] == "NOT_EVALUABLE"
    assert result["abstention_reason"] == "timestamps_must_be_timezone_aware"


def test_bad_manifest_hash_is_rejected():
    result = predict_piste_opening(item(source_manifest_sha256="not-a-hash"), artifact())
    assert result["status"] == "NOT_EVALUABLE"


def test_non_monotone_calibrator_is_rejected():
    result = predict_piste_opening(item(), artifact(isotonic_y=(0.1, 0.8, 0.7)))
    assert result["status"] == "NOT_EVALUABLE"
    assert "isotonic_y_not_monotone" in result["abstention_reason"]


def test_raw_score_outside_unit_interval_is_rejected():
    result = predict_piste_opening(item(raw_open_score=1.2), artifact())
    assert result["status"] == "NOT_EVALUABLE"


def test_duplicate_piste_ids_are_rejected():
    with pytest.raises(ValueError, match="duplicate_piste_id_in_request"):
        predict_piste_openings([item(), item()], artifact())


def test_batch_keeps_one_result_per_piste():
    result = predict_piste_openings([item(), item(piste_id="for-002")], artifact())
    assert [row["piste_id"] for row in result] == ["for-001", "for-002"]
    assert result[0]["status"] == "PREDICTION_AVAILABLE"
    assert result[1]["status"] == "NOT_EVALUABLE"


def test_catalogue_batch_returns_one_abstention_for_each_of_147_pistes():
    forecasts = [
        PisteForecastInput(
            piste_id=piste.id,
            resort=piste.resort,
            issued_at=ISSUED,
            valid_at=ISSUED + timedelta(hours=24),
            feature_cutoff_at=ISSUED,
            latest_feature_at=ISSUED,
            raw_open_score=None,
            source_manifest_sha256=None,
            feature_status="MISSING",
        )
        for piste in PISTES
    ]
    results = predict_piste_openings(forecasts, None)
    assert len(PISTES) == 147
    assert len(results) == 147
    assert {row["piste_id"] for row in results} == {piste.id for piste in PISTES}
    assert all(row["status"] == "NOT_EVALUABLE" for row in results)
    assert all(row["probability_open"] is None for row in results)
