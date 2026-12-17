import hashlib
import json

from scripts.piste_dataset.paired_dataset import load_paired_dataset


def _write(tmp_path, row):
    path = tmp_path / "pairs.jsonl"
    path.write_text(json.dumps(row) + "\n", encoding="utf-8")
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    manifest = {
        "source_id": "operator-archive-v1",
        "source_url": "https://example.invalid/archive",
        "retrieved_at_utc": "2026-12-17T10:00:00Z",
        "license": "test-only",
        "sha256": sha,
        "schema_version": "1",
        "record_kind": "piste_forecast_label_pairs",
    }
    return path, manifest


def _row(status="OPEN", archived="2026-12-16T08:00:00Z"):
    return {
        "piste_id": "for-001",
        "resort": "Formigal",
        "issue_time": "2026-12-16T09:00:00Z",
        "target_time": "2026-12-16T12:00:00Z",
        "forecast": {
            "model_id": "ECMWF-IFS",
            "init_time": "2026-12-16T00:00:00Z",
            "published_at": "2026-12-16T06:00:00Z",
            "archived_at": archived,
            "source_id": "ecmwf-archive",
            "source_record_id": "ifs-20261216-00-for001",
            "valid_time": "2026-12-16T12:00:00Z",
            "lead_hours": 12,
            "features": {"temperature_2m_c": -2.0, "precipitation_mm": 1.5},
        },
        "label": {
            "status": status,
            "status_time": "2026-12-16T12:00:00Z",
            "recorded_at": "2026-12-16T12:05:00Z",
            "source_id": "aramon-daily-part",
            "source_record_id": "part-20261216-for-001",
        },
        "snow_observations": [],
    }


def test_accepts_provenanced_preissue_forecast_and_operator_label(tmp_path):
    path, manifest = _write(tmp_path, _row())
    result = load_paired_dataset(path, manifest)
    assert result["status"] == "READY"
    assert result["accepted"] == 1
    assert result["pairs"][0]["label"] == "OPEN"
    assert result["pairs"][0]["horizon_hours"] == 3


def test_rejects_forecast_archived_after_issue_time(tmp_path):
    path, manifest = _write(tmp_path, _row(archived="2026-12-16T09:01:00Z"))
    result = load_paired_dataset(path, manifest)
    assert result["status"] == "NO_EVALUABLE"
    assert result["accepted"] == 0
    assert "FORECAST_NOT_AVAILABLE_AT_ISSUE_OR_INVALID_HORIZON" in result["rejections"][0]["code"]


def test_excludes_partial_labels_from_binary_target_by_default(tmp_path):
    path, manifest = _write(tmp_path, _row(status="PARTIAL"))
    result = load_paired_dataset(path, manifest)
    assert result["status"] == "NO_EVALUABLE"
    assert result["accepted"] == 0
    assert "LABEL_EXCLUDED:PARTIAL" in result["rejections"][0]["code"]


def test_rejects_file_hash_mismatch(tmp_path):
    path, manifest = _write(tmp_path, _row())
    manifest["sha256"] = "0" * 64
    result = load_paired_dataset(path, manifest)
    assert result["status"] == "REJECTED"
    assert result["pairs"] == []
    assert "FILE_SHA256_MISMATCH" in result["rejections"]


def test_rejects_naive_timestamps(tmp_path):
    row = _row()
    row["issue_time"] = "2026-12-16T09:00:00"
    path, manifest = _write(tmp_path, row)
    result = load_paired_dataset(path, manifest)
    assert result["accepted"] == 0
    assert "issue_time:TIMEZONE_REQUIRED" in result["rejections"][0]["code"]


def test_excludes_both_rows_when_pair_key_is_duplicated(tmp_path):
    row = _row()
    path = tmp_path / "pairs.jsonl"
    path.write_text(json.dumps(row) + "\n" + json.dumps(row) + "\n", encoding="utf-8")
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    manifest = {
        "source_id": "operator-archive-v1", "source_url": "https://example.invalid/archive",
        "retrieved_at_utc": "2026-12-17T10:00:00Z", "license": "test-only",
        "sha256": sha, "schema_version": "1", "record_kind": "piste_forecast_label_pairs",
    }
    result = load_paired_dataset(path, manifest)
    assert result["accepted"] == 0
    assert result["pairs"] == []
    assert len(result["rejections"]) == 2
