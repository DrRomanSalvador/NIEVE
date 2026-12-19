"""Fail-closed per-piste opening probabilities.

This module deliberately does not train a model or infer operator decisions from
snow continuity. It only emits probabilities when a separately evaluated,
sealed, scope-matched calibration artifact is supplied. Until then it abstains.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import math
import re
from typing import Iterable

_SHA256 = re.compile(r"^[0-9a-f]{64}$")


def _aware(value: datetime | None) -> bool:
    return value is not None and value.tzinfo is not None and value.utcoffset() is not None


def _utc(value: datetime) -> datetime:
    return value.astimezone(timezone.utc)


def _sha256(value: str | None) -> bool:
    return isinstance(value, str) and _SHA256.fullmatch(value) is not None


@dataclass(frozen=True)
class CalibratedOpeningArtifact:
    """Metadata and isotonic map for an independently evaluated model.

    validation_status is an explicit evidence gate, not a claim that this
    module independently audits the report. The report and dataset manifests
    must be reviewed by the project validation owner before this artifact is
    admitted to production.
    """

    model_version: str
    calibration_version: str
    validation_status: str
    validated_resorts: tuple[str, ...]
    validated_piste_ids: tuple[str, ...]
    horizon_hours: int
    holdout_sealed: bool
    dataset_manifest_sha256: str
    validation_report_sha256: str
    acceptance_criteria_id: str
    isotonic_x: tuple[float, ...]
    isotonic_y: tuple[float, ...]

    def validation_errors(self) -> tuple[str, ...]:
        errors: list[str] = []
        if self.validation_status != "VALIDATED_FOR_SCOPE":
            errors.append("artifact_not_validated_for_scope")
        if not self.holdout_sealed:
            errors.append("external_holdout_not_sealed")
        if not self.model_version or not self.calibration_version:
            errors.append("missing_model_or_calibration_version")
        if not self.validated_resorts or not self.validated_piste_ids:
            errors.append("empty_validated_scope")
        if self.horizon_hours <= 0:
            errors.append("invalid_horizon")
        if not _sha256(self.dataset_manifest_sha256):
            errors.append("invalid_dataset_manifest_sha256")
        if not _sha256(self.validation_report_sha256):
            errors.append("invalid_validation_report_sha256")
        if not self.acceptance_criteria_id:
            errors.append("missing_preregistered_acceptance_criteria")
        if len(self.isotonic_x) < 2 or len(self.isotonic_x) != len(self.isotonic_y):
            errors.append("invalid_isotonic_knot_count")
        elif any(not math.isfinite(v) or not 0.0 <= v <= 1.0 for v in self.isotonic_x + self.isotonic_y):
            errors.append("isotonic_knots_out_of_range")
        else:
            if any(a >= b for a, b in zip(self.isotonic_x, self.isotonic_x[1:])):
                errors.append("isotonic_x_not_strictly_increasing")
            if any(a > b for a, b in zip(self.isotonic_y, self.isotonic_y[1:])):
                errors.append("isotonic_y_not_monotone")
        if len(set(self.validated_piste_ids)) != len(self.validated_piste_ids):
            errors.append("duplicate_piste_in_validated_scope")
        return tuple(errors)

    def calibrate(self, raw_score: float) -> float:
        if not math.isfinite(raw_score) or not 0.0 <= raw_score <= 1.0:
            raise ValueError("raw_open_score_must_be_finite_probability")
        x, y = self.isotonic_x, self.isotonic_y
        if raw_score <= x[0]:
            return y[0]
        if raw_score >= x[-1]:
            return y[-1]
        for index in range(1, len(x)):
            if raw_score <= x[index]:
                fraction = (raw_score - x[index - 1]) / (x[index] - x[index - 1])
                return y[index - 1] + fraction * (y[index] - y[index - 1])
        return y[-1]


@dataclass(frozen=True)
class PisteForecastInput:
    piste_id: str
    resort: str
    issued_at: datetime
    valid_at: datetime
    feature_cutoff_at: datetime | None
    latest_feature_at: datetime | None
    raw_open_score: float | None
    source_manifest_sha256: str | None
    feature_status: str = "READY"


def _abstention(piste_id: str, reason: str, *, issued_at: datetime | None = None,
                valid_at: datetime | None = None) -> dict:
    return {
        "piste_id": piste_id,
        "status": "NOT_EVALUABLE",
        "event": "OPEN_AT_VALID_TIME",
        "probability_open": None,
        "probability_closed": None,
        "issued_at": _utc(issued_at).isoformat() if _aware(issued_at) else None,
        "valid_at": _utc(valid_at).isoformat() if _aware(valid_at) else None,
        "abstention_reason": reason,
    }


def predict_piste_opening(item: PisteForecastInput,
                          artifact: CalibratedOpeningArtifact | None) -> dict:
    """Return a calibrated event probability, or an explicit abstention."""
    if not item.piste_id or not item.resort:
        return _abstention(item.piste_id, "missing_piste_identity")
    if not _aware(item.issued_at) or not _aware(item.valid_at):
        return _abstention(item.piste_id, "timestamps_must_be_timezone_aware")
    issued, valid = _utc(item.issued_at), _utc(item.valid_at)
    if valid <= issued:
        return _abstention(item.piste_id, "valid_time_must_follow_issue_time", issued_at=issued, valid_at=valid)
    if item.feature_status != "READY":
        return _abstention(item.piste_id, "features_not_ready", issued_at=issued, valid_at=valid)
    if not _aware(item.feature_cutoff_at) or not _aware(item.latest_feature_at):
        return _abstention(item.piste_id, "feature_timestamps_missing_or_naive", issued_at=issued, valid_at=valid)
    if _utc(item.feature_cutoff_at) > issued or _utc(item.latest_feature_at) > issued:
        return _abstention(item.piste_id, "temporal_leakage_feature_after_issue_time", issued_at=issued, valid_at=valid)
    if not _sha256(item.source_manifest_sha256):
        return _abstention(item.piste_id, "invalid_source_manifest_sha256", issued_at=issued, valid_at=valid)
    if item.raw_open_score is None or not math.isfinite(item.raw_open_score) or not 0.0 <= item.raw_open_score <= 1.0:
        return _abstention(item.piste_id, "raw_model_score_missing_or_invalid", issued_at=issued, valid_at=valid)
    if artifact is None:
        return _abstention(item.piste_id, "validated_calibration_artifact_missing", issued_at=issued, valid_at=valid)
    errors = artifact.validation_errors()
    if errors:
        return _abstention(item.piste_id, ";".join(errors), issued_at=issued, valid_at=valid)
    if item.resort not in artifact.validated_resorts or item.piste_id not in artifact.validated_piste_ids:
        return _abstention(item.piste_id, "piste_or_resort_outside_validated_scope", issued_at=issued, valid_at=valid)
    if (valid - issued).total_seconds() != artifact.horizon_hours * 3600:
        return _abstention(item.piste_id, "forecast_horizon_outside_validated_scope", issued_at=issued, valid_at=valid)

    probability_open = artifact.calibrate(item.raw_open_score)
    return {
        "piste_id": item.piste_id,
        "resort": item.resort,
        "status": "PREDICTION_AVAILABLE",
        "event": "OPEN_AT_VALID_TIME",
        "probability_open": probability_open,
        "probability_closed": 1.0 - probability_open,
        "issued_at": issued.isoformat(),
        "valid_at": valid.isoformat(),
        "horizon_hours": artifact.horizon_hours,
        "model_version": artifact.model_version,
        "calibration_version": artifact.calibration_version,
        "calibration_method": "isotonic_piecewise_linear",
        "validation_status": artifact.validation_status,
        "dataset_manifest_sha256": artifact.dataset_manifest_sha256,
        "validation_report_sha256": artifact.validation_report_sha256,
        "source_manifest_sha256": item.source_manifest_sha256,
        "abstention_reason": None,
        "interpretation": "Probability of the operator-reported OPEN label at valid_at; not a safety or snow-depth probability.",
    }


def predict_piste_openings(items: Iterable[PisteForecastInput],
                           artifact: CalibratedOpeningArtifact | None) -> list[dict]:
    """Predict independently for each piste; reject duplicate identities."""
    materialized = list(items)
    ids = [item.piste_id for item in materialized]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate_piste_id_in_request")
    return [predict_piste_opening(item, artifact) for item in materialized]
