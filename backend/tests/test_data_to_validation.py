from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

import pytest

from app.data_to_validation import coverage_summary, evaluate, read_normalized, run, verify_raw_manifest, write_diagnostic_plots

FIELDS = [
    "station_id", "valid_time", "variable", "value", "unit", "source",
    "license", "retrieved_at", "quality_flag", "record_type", "source_type", "issue_time", "season",
]


def row(station, valid, variable, value, record_type, issue, season, quality="good"):
    return {
        "station_id": station, "valid_time": valid, "variable": variable,
        "value": str(value), "unit": {"snow_depth_cm": "cm", "temperature_c": "degC", "snow_density_kg_m3": "kg/m3", "swe_mm": "mm", "precipitation_mm": "mm", "wind_speed_ms": "m/s", "shortwave_radiation_w_m2": "W/m2", "snowline_m": "m", "ros_event": "1", "ros_probability": "1"}[variable],
        "source": "fixture-observation" if record_type == "observation" else "fixture-model", "license": "SYNTHETIC_TEST_FIXTURE",
        "retrieved_at": valid if record_type == "observation" else issue, "quality_flag": quality,
        "record_type": record_type, "source_type": "in_situ_observation" if record_type == "observation" else "model_output", "issue_time": issue, "season": season,
    }


def test_temporal_holdout_uses_prior_persistence_and_training_climatology():
    rows = [
        row("S1", "2024-01-01T00:00:00Z", "snow_depth_cm", 100, "observation", "", "2023-2024"),
        row("S1", "2024-01-02T00:00:00Z", "snow_depth_cm", 110, "observation", "", "2023-2024"),
        row("S1", "2025-01-01T00:00:00Z", "snow_depth_cm", 120, "observation", "", "2024-2025"),
        row("S1", "2025-01-02T00:00:00Z", "snow_depth_cm", 125, "observation", "", "2024-2025"),
        row("S1", "2026-01-01T00:00:00Z", "snow_depth_cm", 130, "observation", "", "2025-2026"),
        row("S1", "2026-01-01T00:00:00Z", "snow_depth_cm", 126, "forecast", "2025-12-31T12:00:00Z", "2025-2026"),
    ]
    result = evaluate(rows, "2025-2026")
    assert result["status"] == "EVALUABLE"
    assert result["training_observation_rows"] == 4
    assert result["matched_snow_depth_pairs"] == 1
    assert result["snow_depth_cm"]["model"]["mae"] == 4
    assert result["snow_depth_cm"]["persistence"]["mae"] == 5
    assert result["snow_depth_cm"]["climatology"]["mae"] == 20


def test_ros_metrics_and_brier_are_calculated_from_observed_events():
    rows = [
        row("S1", "2024-01-01T00:00:00Z", "ros_event", 0, "observation", "", "2023-2024"),
        row("S1", "2024-01-02T00:00:00Z", "ros_event", 1, "observation", "", "2023-2024"),
        row("S1", "2025-01-01T00:00:00Z", "ros_event", 1, "observation", "", "2024-2025"),
        row("S1", "2026-01-01T00:00:00Z", "ros_event", 1, "observation", "", "2025-2026"),
        row("S1", "2026-01-01T00:00:00Z", "ros_probability", 0.8, "forecast", "2025-12-31T12:00:00Z", "2025-2026"),
    ]
    result = evaluate(rows, "2025-2026")
    assert result["ros"]["n"] == 1
    assert result["ros"]["precision"] == 1
    assert result["ros"]["recall"] == 1
    assert result["ros"]["false_positives"] == 0
    assert result["ros"]["brier"] == pytest.approx(0.04)
    assert result["ros"]["calibration"]["expected_calibration_error"] == pytest.approx(0.2)


def test_missing_values_are_not_zero_filled_and_bad_qc_is_excluded(tmp_path):
    path = tmp_path / "observations.csv"
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerow(row("S1", "2025-01-01T00:00:00Z", "snow_depth_cm", "", "observation", "", "2024-2025", "missing"))
        writer.writerow(row("S1", "2025-01-02T00:00:00Z", "snow_depth_cm", 0, "observation", "", "2024-2025", "rejected"))
    loaded = read_normalized(path)
    assert loaded[0]["value"] == ""
    assert loaded[0]["quality_flag"] == "missing"
    assert loaded[1]["quality_flag"] == "rejected"


def test_raw_manifest_checks_sha256_and_required_provenance(tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    content = b"raw,source,data\n"
    (raw / "a.csv").write_bytes(content)
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"entries": [{
        "file": "a.csv", "source": "AEMET", "url": "https://example.invalid/a.csv",
        "downloaded_at": "2026-12-19T12:00:00Z", "license": "public terms", "validation_use": True, "commercial_use": True,
        "unit": "cm", "coverage": "station S1, dates 2020-2021",
        "sha256": hashlib.sha256(content).hexdigest(),
    }]}))
    assert verify_raw_manifest(raw, manifest)["status"] == "PASS"
    (raw / "a.csv").write_bytes(b"tampered")
    assert verify_raw_manifest(raw, manifest)["status"] == "BLOCKED"


def test_empty_repository_dataset_is_no_go_not_zero_metrics(tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    manifest = raw / "manifest.json"
    manifest.write_text(json.dumps({"entries": []}))
    normalized = tmp_path / "observations.csv"
    normalized.write_text(",".join(FIELDS) + "\n")
    result = run(raw, manifest, normalized, "2025-2026")
    assert result["decision"] == "NO-GO"
    assert result["evaluation"]["matched_snow_depth_pairs"] == 0
    assert result["evaluation"]["snow_depth_cm"]["model"]["mae"] is None


def test_raw_manifest_separates_validation_and_commercial_permission(tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    content = b"not licensed for commercial use"
    (raw / "restricted.csv").write_bytes(content)
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"entries": [{
        "file": "restricted.csv", "source": "restricted", "url": "https://example.invalid",
        "downloaded_at": "2026-12-19T12:00:00Z", "license": "non-commercial",
        "validation_use": True, "commercial_use": False, "unit": "cm", "coverage": "test",
        "sha256": hashlib.sha256(content).hexdigest(),
    }]}))
    result = verify_raw_manifest(raw, manifest)
    assert result["status"] == "PASS"
    assert result["commercial_use_cleared"] is False
    assert result["commercial_use_uncleared_sources"] == ["restricted"]



def test_coverage_summary_reports_station_time_qc_and_missing_without_zero_fill():
    rows = [
        row("AEMET-9445L", "2025-01-01T00:00:00Z", "snow_depth_cm", "", "observation", "", "2024-2025", "missing"),
        row("AEMET-9445L", "2025-01-02T00:00:00Z", "temperature_c", -2, "observation", "", "2024-2025"),
        row("CHE-N003", "2025-01-03T00:00:00Z", "snow_depth_cm", 45, "forecast", "2025-01-02T12:00:00Z", "2024-2025"),
    ]
    summary = coverage_summary(rows)
    assert summary["total_rows"] == 3
    assert summary["observation_rows"] == 2
    assert summary["forecast_rows"] == 1
    assert summary["station_count"] == 2
    assert summary["temporal_start_utc"] == "2025-01-01T00:00:00+00:00"
    assert summary["temporal_end_utc"] == "2025-01-03T00:00:00+00:00"
    assert summary["missing_value_rows"] == 1
    assert summary["coordinates_available"] is False


def test_diagnostic_plots_are_only_written_for_real_matched_pairs(tmp_path):
    blocked = write_diagnostic_plots({"diagnostic_series": []}, tmp_path / "empty")
    assert blocked == {"status": "NOT_GENERATED_NO_MATCHED_PAIRS", "files": []}
    rows = [
        row("S1", "2024-01-01T00:00:00Z", "snow_depth_cm", 100, "observation", "", "2023-2024"),
        row("S1", "2024-01-02T00:00:00Z", "snow_depth_cm", 110, "observation", "", "2023-2024"),
        row("S1", "2025-01-01T00:00:00Z", "snow_depth_cm", 120, "observation", "", "2024-2025"),
        row("S1", "2025-01-02T00:00:00Z", "snow_depth_cm", 125, "observation", "", "2024-2025"),
        row("S1", "2026-01-01T00:00:00Z", "snow_depth_cm", 130, "observation", "", "2025-2026"),
        row("S1", "2026-01-01T00:00:00Z", "snow_depth_cm", 126, "forecast", "2025-12-31T12:00:00Z", "2025-2026"),
    ]
    result = evaluate(rows, "2025-2026")
    generated = write_diagnostic_plots(result, tmp_path / "plots")
    assert generated["status"] == "GENERATED"
    assert generated["n"] == 1
    assert all(Path(path).is_file() for path in generated["files"])



def test_reanalysis_is_not_accepted_as_independent_snow_depth_ground_truth():
    rows = [
        row("S1", "2024-01-01T00:00:00Z", "snow_depth_cm", 100, "observation", "", "2023-2024"),
        row("S1", "2024-01-02T00:00:00Z", "snow_depth_cm", 110, "observation", "", "2023-2024"),
        row("S1", "2025-01-01T00:00:00Z", "snow_depth_cm", 120, "observation", "", "2024-2025"),
        row("S1", "2025-01-02T00:00:00Z", "snow_depth_cm", 125, "observation", "", "2024-2025"),
        row("S1", "2026-01-01T00:00:00Z", "snow_depth_cm", 130, "observation", "", "2025-2026"),
        row("S1", "2026-01-01T00:00:00Z", "snow_depth_cm", 126, "forecast", "2025-12-31T12:00:00Z", "2025-2026"),
    ]
    for item in rows:
        if item["record_type"] == "observation":
            item["source_type"] = "reanalysis"
            item["source"] = "ERA5-Land"
    result = evaluate(rows, "2025-2026")
    assert result["matched_snow_depth_pairs"] == 0
    assert result["status"] == "BLOCKED_NO_MATCHED_INDEPENDENT_PAIRS"


def test_same_provider_forecast_and_observation_are_not_independent():
    rows = [
        row("S1", "2024-01-01T00:00:00Z", "snow_depth_cm", 100, "observation", "", "2023-2024"),
        row("S1", "2024-01-02T00:00:00Z", "snow_depth_cm", 110, "observation", "", "2023-2024"),
        row("S1", "2025-01-01T00:00:00Z", "snow_depth_cm", 120, "observation", "", "2024-2025"),
        row("S1", "2025-01-02T00:00:00Z", "snow_depth_cm", 125, "observation", "", "2024-2025"),
        row("S1", "2026-01-01T00:00:00Z", "snow_depth_cm", 130, "observation", "", "2025-2026"),
        row("S1", "2026-01-01T00:00:00Z", "snow_depth_cm", 126, "forecast", "2025-12-31T12:00:00Z", "2025-2026"),
    ]
    for item in rows:
        item["source"] = "same-provider"
    result = evaluate(rows, "2025-2026")
    assert result["matched_snow_depth_pairs"] == 0
    assert result["status"] == "BLOCKED_NO_MATCHED_INDEPENDENT_PAIRS"


def test_persistence_and_climatology_exclude_data_retrieved_after_forecast_issue():
    rows = [
        row("S1", "2024-01-01T00:00:00Z", "snow_depth_cm", 100, "observation", "", "2023-2024"),
        row("S1", "2024-01-02T00:00:00Z", "snow_depth_cm", 110, "observation", "", "2023-2024"),
        row("S1", "2025-01-01T00:00:00Z", "snow_depth_cm", 120, "observation", "", "2024-2025"),
        row("S1", "2025-01-02T00:00:00Z", "snow_depth_cm", 125, "observation", "", "2024-2025"),
        row("S1", "2026-01-01T00:00:00Z", "snow_depth_cm", 130, "observation", "", "2025-2026"),
        row("S1", "2026-01-01T00:00:00Z", "snow_depth_cm", 126, "forecast", "2025-12-31T12:00:00Z", "2025-2026"),
    ]
    for item in rows:
        if item["record_type"] == "observation":
            item["retrieved_at"] = "2026-01-02T00:00:00Z"
    result = evaluate(rows, "2025-2026")
    assert result["matched_snow_depth_pairs"] == 0
    assert result["status"] == "BLOCKED_NO_MATCHED_INDEPENDENT_PAIRS"


def test_missing_validation_permission_blocks_metrics_even_when_normalized_rows_exist(tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    content = b"restricted source"
    (raw / "restricted.csv").write_bytes(content)
    manifest = raw / "manifest.json"
    manifest.write_text(json.dumps({"entries": [{
        "file": "restricted.csv", "source": "CHE-SAIH", "url": "https://example.invalid/restricted.csv",
        "downloaded_at": "2026-12-19T12:00:00Z", "license": "commercial terms unconfirmed",
        "validation_use": False, "commercial_use": False, "unit": "mixed", "coverage": "station N003",
        "sha256": hashlib.sha256(content).hexdigest(),
    }]}))
    normalized = tmp_path / "observations.csv"
    with normalized.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerow(row("N003", "2025-01-01T00:00:00Z", "snow_depth_cm", 20, "observation", "", "2024-2025"))
    result = run(raw, manifest, normalized, "2025-2026")
    assert result["decision"] == "NO-GO"
    assert result["evaluation"]["status"] == "BLOCKED_RAW_MANIFEST"
    assert result["evaluation"]["snow_depth_cm"]["model"]["mae"] is None
