"""Strict per-piste forecast/operational-label pairing for scientific backtests.

Input is an operator-curated JSONL archive. This module does not infer piste
states from snow depth, weather, colours, sector reports or model output.
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ALLOWED_STATUS = {"OPEN", "CLOSED", "PARTIAL", "UNKNOWN"}
BINARY_STATUS = {"OPEN", "CLOSED"}


class DatasetError(ValueError):
    pass


def _time(value: Any, field: str) -> datetime:
    if not isinstance(value, str) or not value:
        raise DatasetError(f"{field}:MISSING")
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise DatasetError(f"{field}:INVALID_ISO8601") from exc
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise DatasetError(f"{field}:TIMEZONE_REQUIRED")
    return dt.astimezone(timezone.utc)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_paired_dataset(path: str | Path, manifest: dict, *,
                        include_partial: bool = False) -> dict:
    """Load verified rows; return accepted pairs and explicit rejection counts.

    Required manifest keys: source_id, source_url, retrieved_at_utc, license,
    sha256, record_kind='piste_forecast_label_pairs', schema_version.
    Each JSONL row carries a forecast archived no later than issue_time and an
    operator label for exactly the target_time. Labels are not predictors.
    """
    source = Path(path)
    digest = _sha(source)
    required = ("source_id", "source_url", "retrieved_at_utc", "license",
                "sha256", "schema_version")
    problems = [f"MANIFEST_MISSING:{k}" for k in required if not manifest.get(k)]
    if manifest.get("record_kind") != "piste_forecast_label_pairs":
        problems.append("RECORD_KIND_INVALID")
    if manifest.get("sha256") != digest:
        problems.append("FILE_SHA256_MISMATCH")
    if manifest.get("retrieved_at_utc"):
        try:
            _time(manifest["retrieved_at_utc"], "retrieved_at_utc")
        except DatasetError as exc:
            problems.append(str(exc))
    if problems:
        return {"status": "REJECTED", "pairs": [], "rejections": problems,
                "file_sha256": digest}

    pairs, rejections, seen, ambiguous_keys = [], [], {}, set()
    for line_no, line in enumerate(source.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            piste_id = str(row["piste_id"]).strip()
            resort = str(row["resort"]).strip()
            if not piste_id or not resort:
                raise DatasetError("PISTE_ID_OR_RESORT_MISSING")
            issue = _time(row["issue_time"], "issue_time")
            target = _time(row["target_time"], "target_time")
            forecast = row["forecast"]
            init = _time(forecast["init_time"], "forecast.init_time")
            published = _time(forecast["published_at"], "forecast.published_at")
            archived = _time(forecast["archived_at"], "forecast.archived_at")
            valid = _time(forecast["valid_time"], "forecast.valid_time")
            lead = float(forecast["lead_hours"])
            if not math.isfinite(lead) or lead <= 0:
                raise DatasetError("FORECAST_LEAD_INVALID")
            if valid != target or valid - init != __import__("datetime").timedelta(hours=lead):
                raise DatasetError("FORECAST_VALID_TIME_OR_LEAD_MISMATCH")
            if init > published or published > archived or archived > issue or issue >= target:
                raise DatasetError("FORECAST_NOT_AVAILABLE_AT_ISSUE_OR_INVALID_HORIZON")
            if not forecast.get("source_id") or not forecast.get("source_record_id"):
                raise DatasetError("FORECAST_PROVENANCE_MISSING")
            model_id = str(forecast["model_id"]).strip()
            if not model_id or any(x in model_id.lower() for x in
                                   ("era5", "cerra", "reanalysis", "synthetic", "fixture", "demo")):
                raise DatasetError("FORECAST_MODEL_NOT_OPERATIONAL_ARCHIVE")
            features = forecast["features"]
            if not isinstance(features, dict) or not features:
                raise DatasetError("FORECAST_FEATURES_MISSING")
            for key, value in features.items():
                if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                    raise DatasetError(f"FORECAST_FEATURE_INVALID:{key}")
            label = row["label"]
            status = str(label["status"]).upper()
            if status not in ALLOWED_STATUS:
                raise DatasetError("OPERATOR_STATUS_INVALID")
            label_time = _time(label["status_time"], "label.status_time")
            recorded = _time(label["recorded_at"], "label.recorded_at")
            if label_time != target or recorded < label_time:
                raise DatasetError("LABEL_TIME_OR_RECORDING_TIME_INVALID")
            if not label.get("source_id") or not label.get("source_record_id"):
                raise DatasetError("LABEL_PROVENANCE_MISSING")
            if status == "UNKNOWN" or (status == "PARTIAL" and not include_partial):
                raise DatasetError(f"LABEL_EXCLUDED:{status}")
            if status not in BINARY_STATUS and not include_partial:
                raise DatasetError("LABEL_NOT_BINARY")
            key = (piste_id, issue.isoformat(), target.isoformat(), model_id)
            # Measurements are retained only when explicitly identified as
            # in-situ and timestamped no later than issue_time.
            measurements = []
            for obs in row.get("snow_observations", []):
                obs_time = _time(obs.get("observed_at"), "snow_observation.observed_at")
                if obs.get("evidence_kind") != "in_situ_observation" or obs_time > issue:
                    raise DatasetError("SNOW_OBSERVATION_NOT_PREISSUE_IN_SITU")
                if not obs.get("source_id") or not obs.get("source_record_id"):
                    raise DatasetError("SNOW_OBSERVATION_PROVENANCE_MISSING")
                value = float(obs["value"])
                if not math.isfinite(value):
                    raise DatasetError("SNOW_OBSERVATION_VALUE_INVALID")
                measurements.append({**obs, "value": value})
            # Reserve the key only after the entire row has passed validation.
            if key in ambiguous_keys:
                raise DatasetError("DUPLICATE_PISTE_ISSUE_TARGET_MODEL")
            if key in seen:
                first_index, first_line = seen.pop(key)
                pairs[first_index] = None
                rejections.append({
                    "line": first_line,
                    "code": "DUPLICATE_PISTE_ISSUE_TARGET_MODEL_BOTH_ROWS_EXCLUDED",
                })
                ambiguous_keys.add(key)
                raise DatasetError("DUPLICATE_PISTE_ISSUE_TARGET_MODEL_BOTH_ROWS_EXCLUDED")
            seen[key] = (len(pairs), line_no)
            pairs.append({
                "piste_id": piste_id, "resort": resort,
                "issue_time": issue.isoformat(), "target_time": target.isoformat(),
                "horizon_hours": (target - issue).total_seconds() / 3600,
                "model_id": model_id, "forecast_source_id": forecast["source_id"],
                "forecast_source_record_id": forecast["source_record_id"],
                "forecast_published_at": published.isoformat(), "forecast_features": features,
                "snow_observations": measurements,
                "label": status, "label_source_id": label["source_id"],
                "label_source_record_id": label["source_record_id"],
                "label_recorded_at": recorded.isoformat(),
                "source_file_sha256": digest,
            })
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            code = str(exc) if isinstance(exc, DatasetError) else f"ROW_INVALID:{type(exc).__name__}:{exc}"
            rejections.append({"line": line_no, "code": code})
    return {
        "status": "READY" if pairs else "NO_EVALUABLE",
        "pairs": [p for p in pairs if p is not None], "accepted": sum(p is not None for p in pairs), "rejections": rejections,
        "file_sha256": digest,
        "label_counts": {s: sum(p is not None and p["label"] == s for p in pairs) for s in sorted(ALLOWED_STATUS)},
    }
