import pytest
from app.model_validation import (
    accumulation_bias, compare_reference_model, continuous_metrics,
    ensemble_interval_metrics, melt_bias, metrics_by_elevation,
    snow_cover_metrics, snow_loss_event_metrics, spatial_holdout_split,
    temporal_forward_split,
)


def test_metrics_preserve_missing_and_compute_signed_bias():
    got = continuous_metrics([{"f": 3, "o": 2}, {"f": None, "o": 4},
                              {"f": 1, "o": 2}], forecast_key="f", observation_key="o")
    assert got == {"n": 2, "missing_pairs": 1, "bias": 0, "mae": 1,
                   "rmse": 1, "status": "SCORED"}


def test_no_pairs_is_not_zero_error():
    got = continuous_metrics([{"f": None, "o": 0}], forecast_key="f", observation_key="o")
    assert got["status"] == "INSUFFICIENT_PAIRED_DATA" and got["rmse"] is None


def test_elevation_strata_are_explicit_and_half_open():
    rows = [{"z": 1499, "f": 2, "o": 1}, {"z": 1500, "f": 4, "o": 2}]
    got = metrics_by_elevation(rows, forecast_key="f", observation_key="o",
                               elevation_key="z", bands_m=[(1000, 1500), (1500, 2000)])
    assert [x["n"] for x in got] == [1, 1]
    with pytest.raises(ValueError):
        metrics_by_elevation(rows, forecast_key="f", observation_key="o",
            elevation_key="z", bands_m=[(1000, 1600), (1500, 2000)])


def test_cover_is_fraction_not_depth():
    assert snow_cover_metrics([{"forecast_snow_cover_fraction": .7,
        "observed_snow_cover_fraction": .5}])["bias"] == pytest.approx(.2)
    with pytest.raises(ValueError):
        snow_cover_metrics([{"forecast_snow_cover_fraction": 10,
            "observed_snow_cover_fraction": .5}])


def test_accumulation_and_melt_are_separate():
    assert accumulation_bias([{"forecast_accumulation_mm_we": 12,
        "observed_accumulation_mm_we": 10}])["bias"] == 2
    assert melt_bias([{"forecast_melt_mm_we": 7,
        "observed_melt_mm_we": 9}])["bias"] == -2


def test_snow_loss_events_are_probability_scored():
    got = snow_loss_event_metrics([
        {"forecast_snow_loss_probability": .8, "observed_snow_loss_event": True},
        {"forecast_snow_loss_probability": .2, "observed_snow_loss_event": False},
    ], probability_threshold=.5)
    assert got["brier_score"] == pytest.approx(.04)
    assert (got["pod"], got["far"], got["csi"]) == (1, 0, 1)


def test_ensemble_interval_coverage_is_empirical():
    got = ensemble_interval_metrics([
        {"forecast_p10": 1, "forecast_p50": 2, "forecast_p90": 3, "observed_value": 2},
        {"forecast_p10": 1, "forecast_p50": 2, "forecast_p90": 3, "observed_value": 4},
    ])
    assert got["p10_p90_coverage"] == .5 and got["mean_interval_width"] == 2


def test_reference_comparison_uses_same_cases_only():
    got = compare_reference_model(
        [{"case_id": "a", "f": 2, "o": 1}, {"case_id": "b", "f": 5, "o": 1}],
        [{"case_id": "a", "f": 3, "o": 1}, {"case_id": "c", "f": 4, "o": 1}],
        forecast_key="f", observation_key="o")
    assert got["matched_cases"] == 1
    assert got["forecast_only_cases"] == got["reference_only_cases"] == 1
    assert got["rmse_skill_vs_reference"] == pytest.approx(1/3)


def test_temporal_forward_split_requires_timezone():
    rows = [{"forecast_issued_at_utc": "2026-01-01T00:00:00Z"},
            {"forecast_issued_at_utc": "2026-01-02T00:00:00+00:00"}]
    train, test = temporal_forward_split(rows, cutoff_utc="2026-01-02T00:00:00Z")
    assert len(train) == len(test) == 1
    with pytest.raises(ValueError):
        temporal_forward_split(rows, cutoff_utc="2026-01-02T00:00:00")


def test_spatial_holdout_keeps_whole_groups_out():
    rows = [{"spatial_group_id": "a"}, {"spatial_group_id": "b"},
            {"spatial_group_id": "a"}]
    train, test = spatial_holdout_split(rows, holdout_groups=["a"])
    assert [r["spatial_group_id"] for r in train] == ["b"]
    assert [r["spatial_group_id"] for r in test] == ["a", "a"]
