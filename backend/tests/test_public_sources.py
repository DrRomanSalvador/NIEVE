import json

import pytest

from app.public_sources import load_public_source_catalog, public_source_summary


def test_public_source_catalog_loads_unique_sources_with_provenance_limits():
    payload = load_public_source_catalog()
    summary = public_source_summary(payload)
    assert summary["total_sources"] >= 8
    assert summary["status_counts"] == {"DISCOVERED": summary["total_sources"]}
    assert all(item["owner"] and item["url"] and item["limits"] for item in summary["sources"])


def test_public_source_catalog_rejects_duplicate_ids(monkeypatch, tmp_path):
    import app.public_sources as module

    duplicate = {
        "schema_version": "1.0",
        "sources": [
            {"id": "same", "name": "A", "owner": "X", "class": ["WEATHER_OBSERVATION"],
             "url": "https://example.test", "coverage": "x", "access": "x", "resolution": "x",
             "cadence": "x", "license_status": "pending", "commercial_use": "pending",
             "status": "DISCOVERED", "limits": ["not piste depth"]},
            {"id": "same", "name": "B", "owner": "Y", "class": ["WEATHER_OBSERVATION"],
             "url": "https://example.test", "coverage": "x", "access": "x", "resolution": "x",
             "cadence": "x", "license_status": "pending", "commercial_use": "pending",
             "status": "DISCOVERED", "limits": ["not piste depth"]}
        ]
    }
    registry = tmp_path / "registry.json"
    registry.write_text(json.dumps(duplicate), encoding="utf-8")
    monkeypatch.setattr(module, "REGISTRY_PATH", registry)
    with pytest.raises(RuntimeError, match="duplicate_or_invalid_id"):
        module.load_public_source_catalog()


def test_public_source_catalog_rejects_missing_limitations(monkeypatch, tmp_path):
    import app.public_sources as module

    payload = {
        "schema_version": "1.0",
        "sources": [{"id": "a", "name": "A", "owner": "X", "class": ["WEATHER_OBSERVATION"],
                     "url": "https://example.test", "coverage": "x", "access": "x", "resolution": "x",
                     "cadence": "x", "license_status": "pending", "commercial_use": "pending",
                     "status": "DISCOVERED", "limits": []}]
    }
    registry = tmp_path / "registry.json"
    registry.write_text(json.dumps(payload), encoding="utf-8")
    monkeypatch.setattr(module, "REGISTRY_PATH", registry)
    with pytest.raises(RuntimeError, match="limits_required"):
        module.load_public_source_catalog()
