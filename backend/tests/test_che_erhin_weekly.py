from pathlib import Path

from app.che_erhin_weekly import (
    che_erhin_weekly_summary,
    load_che_erhin_weekly_snapshot,
    resolve_snapshot_path,
)


def test_che_weekly_report_exposes_gallego_basin_model_outputs_without_piste_mapping():
    payload = load_che_erhin_weekly_snapshot()
    result = che_erhin_weekly_summary(payload)
    assert result["report_date"] == "2026-12-14"
    assert result["provenance"]["data_class"] == "MODEL_OUTPUT"
    assert result["provenance"]["field_observations_included"] is False
    assert {row["control_point_id"] for row in result["records"]} == {6, 7}
    bubal = next(row for row in result["records"] if row["control_point_id"] == 6)
    assert bubal["snow_reserve_hm3"] == 22.5
    assert bubal["forecast_snow_variation_7d_hm3"] == 35.8
    assert "not measured" in result["notice"]


def test_che_weekly_report_does_not_claim_panticosa_or_piste_support():
    result = che_erhin_weekly_summary()
    assert "not ski resorts or pistes" in result["spatial_support"]
    assert any("Do not spatially downscale" in item for item in result["limitations"])


def test_che_weekly_snapshot_resolves_from_container_module_layout():
    expected = Path("/app/data/che_erhin_weekly_2026_12_14.json")
    resolved = resolve_snapshot_path(
        "/app/app/che_erhin_weekly.py",
        exists=lambda candidate: candidate == expected,
    )
    assert resolved == expected


def test_docker_image_copies_che_weekly_snapshot():
    repository_root = Path(__file__).resolve().parents[2]
    dockerfile = (repository_root / "backend" / "Dockerfile").read_text(encoding="utf-8")
    assert (
        "COPY data/che_erhin_weekly_2026_12_14.json "
        "/app/data/che_erhin_weekly_2026_12_14.json"
    ) in dockerfile
