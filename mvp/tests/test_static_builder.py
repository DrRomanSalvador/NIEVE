from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest


REPO_ROOT = Path(__file__).resolve().parents[2]
BUILDER_PATH = REPO_ROOT / "scripts" / "build_free_mvp_site.py"
SPEC = importlib.util.spec_from_file_location("nieve_static_builder", BUILDER_PATH)
assert SPEC is not None and SPEC.loader is not None
builder = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(builder)


def prepare_builder(tmp_path: Path, monkeypatch, *, mixed_generation: bool = False) -> tuple[Path, Path]:
    root = tmp_path / "repo"
    (root / "mvp").mkdir(parents=True)
    (root / "mvp" / "index.html").write_text("<!doctype html><title>NIEVE</title>", encoding="utf-8")
    current = root / "data" / "current"
    snapshots = root / "data" / "snapshots"
    site = root / "site"
    current.mkdir(parents=True)
    snapshots.mkdir(parents=True)
    generation = "2026-12-22T00:00:00Z"

    for index, name in enumerate(builder.CONTRACTS):
        payload = {
            "schema_version": "1.0",
            "generated_at": "2026-12-22T00:06:00Z" if mixed_generation and index == 0 else generation,
            "status": "AVAILABLE",
            "source": "fixture",
        }
        (current / f"{name}.json").write_text(
            json.dumps(payload, ensure_ascii=False, allow_nan=False),
            encoding="utf-8",
        )
    (snapshots / "snapshot-1.json").write_text('{"fixture":true}', encoding="utf-8")

    monkeypatch.setattr(builder, "ROOT", root)
    monkeypatch.setattr(builder, "CURRENT", current)
    monkeypatch.setattr(builder, "SNAPSHOTS", snapshots)
    monkeypatch.setattr(builder, "SITE", site)
    return site, current


def test_static_builder_publishes_all_contracts_and_snapshot_history(tmp_path, monkeypatch):
    site, current = prepare_builder(tmp_path, monkeypatch)

    builder.main()

    assert (site / "index.html").is_file()
    assert len(list((site / "data" / "current").glob("*.json"))) == 8
    assert (site / "data" / "snapshots" / "snapshot-1.json").is_file()
    for name in builder.CONTRACTS:
        published = json.loads((site / "data" / "current" / f"{name}.json").read_text(encoding="utf-8"))
        assert published["generated_at"] == "2026-12-22T00:00:00Z"


def test_static_builder_rejects_mixed_refresh_generations(tmp_path, monkeypatch):
    site, _ = prepare_builder(tmp_path, monkeypatch, mixed_generation=True)

    with pytest.raises(ValueError, match="contracts do not share one atomic refresh generation"):
        builder.main()

    assert list((site / "data" / "current").glob("*.json")) == []


def test_static_builder_rejects_invalid_contract_schema(tmp_path, monkeypatch):
    site, current = prepare_builder(tmp_path, monkeypatch)
    (current / "alerts.json").write_text(
        json.dumps({"schema_version": "99.0", "generated_at": "2026-12-22T00:00:00Z", "status": "AVAILABLE"}),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="invalid contract: alerts"):
        builder.main()

    assert list((site / "data" / "current").glob("*.json")) == []


def test_static_builder_restores_previous_site_when_publish_swap_fails(tmp_path, monkeypatch):
    site = tmp_path / "site"
    staging = tmp_path / ".site-staging"
    site.mkdir()
    staging.mkdir()
    (site / "previous-release.txt").write_text("last-good", encoding="utf-8")
    (staging / "new-release.txt").write_text("candidate", encoding="utf-8")

    original_replace = Path.replace

    def fail_staging_swap(self, target):
        if self == staging:
            raise OSError("simulated directory swap failure")
        return original_replace(self, target)

    monkeypatch.setattr(Path, "replace", fail_staging_swap)

    with pytest.raises(OSError, match="simulated directory swap failure"):
        builder.publish_staging_directory(staging, site)

    assert (site / "previous-release.txt").read_text(encoding="utf-8") == "last-good"
    assert not (site / "new-release.txt").exists()
    assert not list(tmp_path.glob(".site.previous-*"))
