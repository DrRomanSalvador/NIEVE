import pytest
from app.model_validation import (
    accumulation_bias, compare_reference_model, continuous_metrics,
    ensemble_interval_metrics, melt_bias, metrics_by_elevation,
    precipitation_by_elevation_metrics, snow_cover_metrics,
    snow_loss_event_metrics, spatial_holdout_split,
    temperature_by_elevation_metrics, temporal_forward_split,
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


def test_temperature_and_precipitation_are_scored_by_elevation():
    bands = [(1000, 1500), (1500, 2000)]
    rows = [
        {"elevation_m": 1200, "forecast_temperature_c": 1,
         "observed_temperature_c": 0, "forecast_precipitation_mm": 4,
         "observed_precipitation_mm": 3},
        {"elevation_m": 1700, "forecast_temperature_c": -2,
         "observed_temperature_c": -1, "forecast_precipitation_mm": 8,
         "observed_precipitation_mm": 10},
    ]
    assert [x["bias"] for x in temperature_by_elevation_metrics(rows, bands_m=bands)] == [1, -1]
    assert [x["bias"] for x in precipitation_by_elevation_metrics(rows, bands_m=bands)] == [1, -2]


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


def test_snow_loss_events_include_true_positive_lead_time():
    got = snow_loss_event_metrics([
        {"forecast_snow_loss_probability": .8, "observed_snow_loss_event": True,
         "forecast_snow_loss_lead_time_hours": 18},
        {"forecast_snow_loss_probability": .2, "observed_snow_loss_event": False},
    ], probability_threshold=.5)
    assert got["brier_score"] == pytest.approx(.04)
    assert (got["pod"], got["far"], got["csi"]) == (1, 0, 1)
    assert got["mean_lead_time_hours"] == 18 and got["lead_time_n"] == 1


def test_ensemble_interval_coverage_is_empirical():
    got = ensemble_interval_metrics([
        {"forecast_p10": 1, "forecast_p50": 2, "forecast_p90": 3, "observed_value": 2},
        {"forecast_p10": 1, "forecast_p50": 2, "forecast_p90": 3, "observed_value": 4},
    ])
    assert got["p10_p90_coverage"] == .5 and got["mean_interval_width"] == 2


def test_reference_comparison_uses_same_cases_and_same_observations():
    got = compare_reference_model(
        [{"case_id": "a", "f": 2, "o": 1}, {"case_id": "b", "f": 5, "o": 1}],
        [{"case_id": "a", "f": 3, "o": 1}, {"case_id": "c", "f": 4, "o": 1}],
        forecast_key="f", observation_key="o")
    assert got["matched_cases"] == 1
    assert got["forecast_only_cases"] == got["reference_only_cases"] == 1
    assert got["rmse_skill_vs_reference"] == pytest.approx(.5)
    with pytest.raises(ValueError):
        compare_reference_model(
            [{"case_id": "a", "f": 2, "o": 1}],
            [{"case_id": "a", "f": 3, "o": 2}],
            forecast_key="f", observation_key="o")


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

def test_precipitation_occurrence_and_conditional_intensity_are_separate():
    from app.model_validation import precipitation_verification_metrics

    got = precipitation_verification_metrics([
        {"forecast_precipitation_mm": 2, "observed_precipitation_mm": 1},
        {"forecast_precipitation_mm": 0, "observed_precipitation_mm": 3},
        {"forecast_precipitation_mm": 2, "observed_precipitation_mm": 0},
        {"forecast_precipitation_mm": 0, "observed_precipitation_mm": 0},
    ], occurrence_threshold_mm=1)
    assert got["occurrence"]["confusion"] == {"tp": 1, "fp": 1, "fn": 1, "tn": 1}
    assert got["occurrence"]["pod"] == pytest.approx(.5)
    assert got["occurrence"]["far"] == pytest.approx(.5)
    assert got["observed_wet_cases_intensity"]["n"] == 2
    assert got["observed_wet_cases_intensity"]["bias"] == pytest.approx(-1)
    assert got["observed_wet_cases_intensity"]["mae"] == pytest.approx(2)


def test_precipitation_rejects_negative_amounts():
    from app.model_validation import precipitation_verification_metrics

    with pytest.raises(ValueError, match="non_negative"):
        precipitation_verification_metrics([
            {"forecast_precipitation_mm": -1, "observed_precipitation_mm": 0},
        ])


def test_snow_cover_iou_uses_fraction_threshold_not_snow_depth():
    from app.model_validation import snow_cover_iou_metrics

    got = snow_cover_iou_metrics([
        {"forecast_snow_cover_fraction": .8, "observed_snow_cover_fraction": .7},
        {"forecast_snow_cover_fraction": .9, "observed_snow_cover_fraction": .3},
        {"forecast_snow_cover_fraction": .2, "observed_snow_cover_fraction": .8},
    ], threshold=.5)
    assert got["confusion"] == {"tp": 1, "fp": 1, "fn": 1, "tn": 0}
    assert got["iou"] == pytest.approx(1/3)
    assert got["f1"] == pytest.approx(.5)


def test_isotonic_calibrator_is_fitted_only_on_disjoint_training_data():
    from app.model_validation import (
        apply_isotonic_probability_calibrator,
        fit_isotonic_probability_calibrator,
        probability_calibration_metrics,
    )

    training = [
        {"case_id": "tr-1", "forecast_snow_loss_probability": .1, "observed_snow_loss_event": False},
        {"case_id": "tr-2", "forecast_snow_loss_probability": .2, "observed_snow_loss_event": True},
        {"case_id": "tr-3", "forecast_snow_loss_probability": .3, "observed_snow_loss_event": False},
        {"case_id": "tr-4", "forecast_snow_loss_probability": .4, "observed_snow_loss_event": True},
    ]
    calibrator = fit_isotonic_probability_calibrator(
        training, dataset_id="train-2025", min_samples=4,
    )
    assert calibrator["status"] == "CALIBRATOR_FIT"
    assert calibrator["training_n"] == 4
    assert calibrator["calibrated_event_frequencies"] == sorted(
        calibrator["calibrated_event_frequencies"]
    )
    evaluation = [
        {"case_id": "te-1", "forecast_snow_loss_probability": .15, "observed_snow_loss_event": True},
        {"case_id": "te-2", "forecast_snow_loss_probability": .8, "observed_snow_loss_event": False},
    ]
    calibrated = apply_isotonic_probability_calibrator(
        evaluation, calibrator, evaluation_dataset_id="test-2026",
    )
    assert calibrated[0]["calibrated_snow_loss_probability"] == pytest.approx(.5)
    assert calibrated[1]["calibrated_snow_loss_probability"] == pytest.approx(1)
    metrics = probability_calibration_metrics(calibrated, bins=5)
    assert metrics["n"] == 2
    assert metrics["brier_score"] is not None
    assert metrics["ece"] is not None


def test_isotonic_calibrator_rejects_training_test_leakage_and_small_samples():
    from app.model_validation import (
        apply_isotonic_probability_calibrator,
        fit_isotonic_probability_calibrator,
    )

    training = [
        {"case_id": "a", "forecast_snow_loss_probability": .1, "observed_snow_loss_event": False},
        {"case_id": "b", "forecast_snow_loss_probability": .2, "observed_snow_loss_event": True},
    ]
    with pytest.raises(ValueError, match="insufficient"):
        fit_isotonic_probability_calibrator(training, dataset_id="train", min_samples=3)
    calibrator = fit_isotonic_probability_calibrator(training, dataset_id="train", min_samples=2)
    with pytest.raises(ValueError, match="distinct"):
        apply_isotonic_probability_calibrator(
            [{"case_id": "c", "forecast_snow_loss_probability": .3,
              "observed_snow_loss_event": True}],
            calibrator, evaluation_dataset_id="train",
        )
    with pytest.raises(ValueError, match="overlap"):
        apply_isotonic_probability_calibrator(
            [{"case_id": "a", "forecast_snow_loss_probability": .3,
              "observed_snow_loss_event": True}],
            calibrator, evaluation_dataset_id="test",
        )

def test_stratified_additive_calibrator_is_train_only_and_applies_to_holdout():
    from app.model_validation import (
        apply_stratified_bias_calibrator, fit_stratified_bias_calibrator,
    )

    training = [
        {"case_id":"tr-1","elevation_band":"1800-2000","lead_time_bucket":"0-6h",
         "forecast_temperature_c":10,"observed_temperature_c":11},
        {"case_id":"tr-2","elevation_band":"1800-2000","lead_time_bucket":"0-6h",
         "forecast_temperature_c":20,"observed_temperature_c":23},
    ]
    calibrator = fit_stratified_bias_calibrator(
        training, dataset_id="train-temp-2025",
        forecast_key="forecast_temperature_c", observation_key="observed_temperature_c",
        stratum_keys=("elevation_band","lead_time_bucket"),
        method="additive", min_samples=2,
    )
    assert calibrator["strata"][0]["correction"] == pytest.approx(2)
    evaluation = [{
        "case_id":"te-1","elevation_band":"1800-2000","lead_time_bucket":"0-6h",
        "forecast_temperature_c":5,
    },{
        "case_id":"te-2","elevation_band":"2000-2200","lead_time_bucket":"0-6h",
        "forecast_temperature_c":5,
    }]
    result = apply_stratified_bias_calibrator(
        evaluation, calibrator, evaluation_dataset_id="test-temp-2026",
    )
    assert result[0]["calibrated_forecast"] == pytest.approx(7)
    assert result[0]["calibration_status"] == "CALIBRATED"
    assert result[1]["calibrated_forecast"] is None
    assert result[1]["calibration_status"] == "NO_MATCHING_STRATUM"


def test_stratified_multiplicative_calibrator_corrects_precipitation_ratio():
    from app.model_validation import (
        apply_stratified_bias_calibrator, fit_stratified_bias_calibrator,
    )

    training = [
        {"case_id":"tr-1","elevation_band":"2000-2250","lead_time_bucket":"6-12h",
         "forecast_precipitation_mm":2,"observed_precipitation_mm":4},
        {"case_id":"tr-2","elevation_band":"2000-2250","lead_time_bucket":"6-12h",
         "forecast_precipitation_mm":4,"observed_precipitation_mm":8},
    ]
    calibrator = fit_stratified_bias_calibrator(
        training, dataset_id="train-precip-2025",
        forecast_key="forecast_precipitation_mm", observation_key="observed_precipitation_mm",
        stratum_keys=("elevation_band","lead_time_bucket"),
        method="multiplicative", min_samples=2,
    )
    assert calibrator["strata"][0]["correction"] == pytest.approx(2)
    result = apply_stratified_bias_calibrator(
        [{"case_id":"te-1","elevation_band":"2000-2250","lead_time_bucket":"6-12h",
          "forecast_precipitation_mm":3}],
        calibrator, evaluation_dataset_id="test-precip-2026",
    )
    assert result[0]["calibrated_forecast"] == pytest.approx(6)


def test_stratified_calibration_rejects_leakage_and_negative_precipitation():
    from app.model_validation import (
        apply_stratified_bias_calibrator, fit_stratified_bias_calibrator,
    )

    training = [
        {"case_id":"tr-1","elevation_band":"1800-2000","lead_time_bucket":"0-6h",
         "forecast_precipitation_mm":2,"observed_precipitation_mm":4},
        {"case_id":"tr-2","elevation_band":"1800-2000","lead_time_bucket":"0-6h",
         "forecast_precipitation_mm":4,"observed_precipitation_mm":8},
    ]
    calibrator = fit_stratified_bias_calibrator(
        training, dataset_id="train-precip",
        forecast_key="forecast_precipitation_mm", observation_key="observed_precipitation_mm",
        method="multiplicative", min_samples=2,
    )
    with pytest.raises(ValueError, match="distinct"):
        apply_stratified_bias_calibrator(
            [{"case_id":"te-1","elevation_band":"1800-2000","lead_time_bucket":"0-6h",
              "forecast_precipitation_mm":3}],
            calibrator, evaluation_dataset_id="train-precip",
        )
    with pytest.raises(ValueError, match="overlap"):
        apply_stratified_bias_calibrator(
            [{"case_id":"tr-1","elevation_band":"1800-2000","lead_time_bucket":"0-6h",
              "forecast_precipitation_mm":3}],
            calibrator, evaluation_dataset_id="test-precip",
        )
    with pytest.raises(ValueError, match="non_negative"):
        fit_stratified_bias_calibrator(
            [{"case_id":"a","elevation_band":"1800-2000","lead_time_bucket":"0-6h",
              "forecast_precipitation_mm":-1,"observed_precipitation_mm":2},
             {"case_id":"b","elevation_band":"1800-2000","lead_time_bucket":"0-6h",
              "forecast_precipitation_mm":1,"observed_precipitation_mm":2}],
            dataset_id="bad", forecast_key="forecast_precipitation_mm",
            observation_key="observed_precipitation_mm", method="multiplicative", min_samples=2,
        )


@pytest.mark.parametrize("bad_value", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_measurements_are_rejected_not_counted_as_missing(bad_value):
    with pytest.raises(ValueError, match="must be finite"):
        continuous_metrics(
            [{"f": bad_value, "o": 1.0}],
            forecast_key="f", observation_key="o",
        )


def test_null_remains_the_only_missing_numeric_measurement():
    got = continuous_metrics(
        [{"f": None, "o": 1.0}, {"f": 2.0, "o": 1.0}],
        forecast_key="f", observation_key="o",
    )
    assert got["n"] == 1
    assert got["missing_pairs"] == 1
    assert got["mae"] == 1.0


def test_temporal_forward_split_keeps_entire_storm_groups_out_of_training():
    rows = [
        {"forecast_issued_at_utc": "2026-01-01T00:00:00Z", "storm_id": "storm-a"},
        {"forecast_issued_at_utc": "2026-01-02T00:00:00Z", "storm_id": "storm-a"},
        {"forecast_issued_at_utc": "2026-01-01T12:00:00Z", "storm_id": "storm-b"},
        {"forecast_issued_at_utc": "2026-01-03T00:00:00Z", "storm_id": "storm-c"},
    ]
    train, test = temporal_forward_split(
        rows, cutoff_utc="2026-01-02T00:00:00Z", group_key="storm_id"
    )
    assert [row["storm_id"] for row in train] == ["storm-b"]
    assert [row["storm_id"] for row in test] == ["storm-a", "storm-a", "storm-c"]
    assert not ({row["storm_id"] for row in train} & {row["storm_id"] for row in test})


def test_temporal_forward_split_rejects_missing_group_identifiers():
    with pytest.raises(ValueError, match="storm_id"):
        temporal_forward_split(
            [{"forecast_issued_at_utc": "2026-01-01T00:00:00Z", "storm_id": None}],
            cutoff_utc="2026-01-02T00:00:00Z", group_key="storm_id",
        )


def test_probability_calibrator_rejects_duplicate_evaluation_case_ids():
    from app.model_validation import (
        apply_isotonic_probability_calibrator,
        fit_isotonic_probability_calibrator,
    )
    training = [
        {"case_id": "tr-1", "forecast_snow_loss_probability": .1, "observed_snow_loss_event": False},
        {"case_id": "tr-2", "forecast_snow_loss_probability": .9, "observed_snow_loss_event": True},
    ]
    calibrator = fit_isotonic_probability_calibrator(
        training, dataset_id="train", min_samples=2,
    )
    duplicate = [
        {"case_id": "eval-1", "forecast_snow_loss_probability": .2},
        {"case_id": "eval-1", "forecast_snow_loss_probability": .8},
    ]
    with pytest.raises(ValueError, match="unique"):
        apply_isotonic_probability_calibrator(
            duplicate, calibrator, evaluation_dataset_id="test",
        )


def test_continuous_calibrator_rejects_duplicate_evaluation_case_ids():
    from app.model_validation import (
        apply_stratified_bias_calibrator, fit_stratified_bias_calibrator,
    )
    training = [
        {"case_id": "tr-1", "band": "high", "forecast": 1.0, "observed": 2.0},
        {"case_id": "tr-2", "band": "high", "forecast": 2.0, "observed": 3.0},
    ]
    calibrator = fit_stratified_bias_calibrator(
        training, dataset_id="train", forecast_key="forecast",
        observation_key="observed", stratum_keys=("band",), min_samples=2,
    )
    duplicate = [
        {"case_id": "eval-1", "band": "high", "forecast": 1.0},
        {"case_id": "eval-1", "band": "high", "forecast": 2.0},
    ]
    with pytest.raises(ValueError, match="unique"):
        apply_stratified_bias_calibrator(
            duplicate, calibrator, evaluation_dataset_id="test",
        )


def test_non_finite_calibration_strata_are_rejected():
    from app.model_validation import fit_stratified_bias_calibrator
    with pytest.raises(ValueError, match="finite"):
        fit_stratified_bias_calibrator(
            [{"case_id": "a", "band": float("nan"), "forecast": 1.0, "observed": 2.0},
             {"case_id": "b", "band": float("nan"), "forecast": 2.0, "observed": 3.0}],
            dataset_id="train", forecast_key="forecast", observation_key="observed",
            stratum_keys=("band",), min_samples=2,
        )
