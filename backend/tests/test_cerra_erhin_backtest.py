import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "backtest_cerra_erhin.py"
SPEC = importlib.util.spec_from_file_location("cerra_erhin_backtest", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def _test_only_cases():
    # Synthetic test fixture only; never used as observations or emitted in the CI report.
    cases = []
    for year in range(2008, 2014):
        for station_index in range(10):
            observed = 100 + 5 * station_index + 3 * (year - 2008)
            reanalysis = 70 + 4 * station_index + 2 * (year - 2008)
            cases.append({
                "station_id": f"N{station_index:03d}",
                "year": year,
                "observed_accumulation_cm": observed,
                "reanalysis_snowfall_sum_cm": reanalysis,
                "reanalysis_precipitation_sum_mm": 800 + 10 * station_index + 4 * (year - 2008),
                "reanalysis_temperature_mean_c": -1.5 + 0.1 * station_index + 0.05 * (year - 2008),
                "reanalysis_wind_speed_mean_kmh": 20 + 0.5 * station_index + 0.2 * (year - 2008),
                "coverage_fraction": 1.0,
                "coverage_by_variable": {
                    "snowfall_sum": 1.0, "precipitation_sum": 1.0,
                    "temperature_2m_mean": 1.0, "wind_speed_10m_mean": 1.0,
                },
                "eligible": True,
            })
    return cases


def test_cerra_hindcast_splits_exclude_target_year_and_station():
    report = MODULE.run_splits(_test_only_cases())
    assert report["status"] == "REANALYSIS_DIAGNOSTIC_SCORED_WITH_FEATURE_SPECIFIC_COVERAGE"
    temporal = report["temporal_forward_oos"]["folds_snowfall_only"]
    spatial = report["spatial_leave_one_station_out"]["folds_snowfall_only"]
    combined = report["combined_spatiotemporal_oos"]["folds_snowfall_only"]
    assert sum(fold["test_cases"] for fold in temporal) == 20
    assert sum(fold["test_cases"] for fold in spatial) == 60
    assert sum(fold["test_cases"] for fold in combined) == 20
    for fold in temporal:
        target_year = int(fold["split"].split("_")[-1])
        assert max(fold["training_years"]) < target_year
        assert {case["year"] for case in fold["raw_cerra"]["cases"]} == {target_year}
    for fold in spatial:
        heldout = fold["split"].rsplit("_", 1)[-1]
        assert heldout not in fold["training_stations"]
        assert {case["station_id"] for case in fold["raw_cerra"]["cases"]} == {heldout}
    for fold in combined:
        year, station = fold["split"].removeprefix("combined_").split("_", 1)
        assert max(fold["training_years"]) < int(year)
        assert station not in fold["training_stations"]
        assert all(case["year"] == int(year) and case["station_id"] == station
                   for case in fold["raw_cerra"]["cases"])
    assert "multivariate_ridge" in report["temporal_forward_oos"]
    assert report["temporal_forward_oos"]["multivariate_ridge"]["metrics"]["n"] == 20


def test_cerra_diagnostics_use_feature_specific_complete_cases_without_imputation():
    cases = _test_only_cases()
    # Mimic the observed 2009 source condition: snowfall is complete, one ancillary
    # temperature aggregate is unavailable. The row remains valid for snowfall-only.
    cases[0]["coverage_by_variable"]["temperature_2m_mean"] = 0.99726
    cases[0]["reanalysis_temperature_mean_c"] = 2.5
    report = MODULE.run_splits(cases)
    assert report["status"] == "REANALYSIS_DIAGNOSTIC_SCORED_WITH_FEATURE_SPECIFIC_COVERAGE"
    assert report["sample_accounting"]["paired_observation_reanalysis_cases"] == 60
    assert report["sample_accounting"]["snowfall_only_complete_cases"] == 60
    assert report["sample_accounting"]["multivariate_complete_cases"] == 59
    assert report["temporal_forward_oos"]["raw_cerra"]["n"] == 20
    assert report["temporal_forward_oos"]["multivariate_ridge"]["metrics"]["n"] == 20
    assert report["sample_accounting"]["missingness_policy"].startswith("complete-case")
    assert cases[0]["coverage_by_variable"]["temperature_2m_mean"] == 0.99726


def test_cerra_diagnostics_exclude_missing_snowfall_without_zero_imputation():
    cases = _test_only_cases()
    cases[0]["reanalysis_snowfall_sum_cm"] = None
    report = MODULE.run_splits(cases)
    assert report["sample_accounting"]["snowfall_only_complete_cases"] == 59
    assert report["sample_accounting"]["multivariate_complete_cases"] == 59
    assert report["temporal_forward_oos"]["raw_cerra"]["n"] == 20
    assert cases[0]["reanalysis_snowfall_sum_cm"] is None


def test_cerra_models_are_compared_with_references_on_identical_station_year_cases():
    cases = _test_only_cases()
    # One row has incomplete temperature coverage and is excluded only from multivariate.
    cases[0]["coverage_by_variable"]["temperature_2m_mean"] = 0.99726

    def reference_rows(selected):
        return [{
            "year": row["year"],
            "station_id": row["station_id"],
            "observed_cm": row["observed_accumulation_cm"],
            "prediction_cm": row["observed_accumulation_cm"] - 5.0,
        } for row in selected]

    baseline = {
        "temporal_rolling_origin": {
            "method": "station historical mean from prior years",
            "cases": reference_rows([r for r in cases if r["year"] in {2012, 2013}]),
        },
        "spatial_leave_one_station_out": {
            "method": "same-year IDW from other stations",
            "cases": reference_rows(cases),
        },
        "combined_spatiotemporal_holdout": {
            "method": "prior-year spatial climatology",
            "cases": reference_rows([r for r in cases if r["year"] in {2012, 2013}]),
        },
    }
    report = MODULE.run_splits(cases, baseline)
    comparisons = report["reference_comparisons"]
    assert comparisons["status"] == "PAIRED_OUT_OF_SAMPLE_REFERENCE_COMPARISONS_COMPLETED"
    temporal = comparisons["comparisons"]["temporal_forward_oos"]
    assert temporal["common_multivariate_complete_cases"]["case_count"] == 20
    assert temporal["common_multivariate_complete_cases"]["multivariate_ridge_vs_reference"]["paired_case_count"] == 20
    assert temporal["common_multivariate_complete_cases"]["multivariate_ridge_vs_reference"]["station_cluster_uncertainty"]["station_cluster_count"] == 10
    spatial = comparisons["comparisons"]["spatial_leave_one_station_out"]
    assert spatial["all_available_cases"]["raw_cerra_vs_reference"]["paired_case_count"] == 60
    assert spatial["all_available_cases"]["multivariate_ridge_vs_reference"]["paired_case_count"] == 59
    assert spatial["common_multivariate_complete_cases"]["case_count"] == 59
    for model in ("raw_cerra_vs_reference", "train_only_linear_correction_vs_reference", "multivariate_ridge_vs_reference"):
        assert spatial["common_multivariate_complete_cases"][model]["paired_case_count"] == 59
        assert spatial["common_multivariate_complete_cases"][model]["same_observation_per_pair"] is True
        assert spatial["common_multivariate_complete_cases"][model]["station_cluster_uncertainty"]["station_cluster_count"] == 10
    combined = comparisons["comparisons"]["combined_spatiotemporal_oos"]
    assert combined["common_multivariate_complete_cases"]["case_count"] == 20


def test_station_cluster_bootstrap_is_deterministic_and_reports_small_cluster_limit():
    values = {"N001": [10.0, 20.0], "N002": [5.0, -2.0], "N003": [-15.0, -10.0]}
    first = MODULE._station_cluster_uncertainty(values)
    second = MODULE._station_cluster_uncertainty(values)
    assert first == second
    assert first["station_cluster_count"] == 3
    assert first["bootstrap_replicates"] == 5000
    assert len(first["station_cluster_bootstrap_ci95_cm"]) == 2
    assert 0.0 <= first["exact_two_sided_sign_test_p"] <= 1.0
    assert "not confirmatory" in first["caveat"]


def test_cerra_field_probe_uses_only_exact_measured_candidate_crosswalks():
    import importlib.util
    from pathlib import Path

    script = Path(__file__).resolve().parents[2] / "scripts" / "probe_cerra_bachimana_2014_snow_depth.py"
    spec = importlib.util.spec_from_file_location("cerra_field_probe", script)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)

    assert module.CANDIDATE_CROSSWALKS == {"N001": "3002", "N004": "6011"}
    payload = {
        "campaigns": [
            {"measured_at": "2014-02-22", "observations": [
                {"station_code": "3002", "observation_status": "MEASURED", "instrument": "Telenivómetro", "snow_depth_cm": 310},
                {"station_code": "6011", "observation_status": "UNREAD", "instrument": "Telenivómetro", "snow_depth_cm": None},
                {"station_code": "5004", "observation_status": "MEASURED", "instrument": "Telenivómetro", "snow_depth_cm": 360, "name_conflict": True},
            ]}
        ]
    }
    assert module.find_field_observation(payload, "2014-02-22", "3002")["snow_depth_cm"] == 310
    assert module.find_field_observation(payload, "2014-02-22", "6011") is None
    assert module.find_field_observation(payload, "2014-02-22", "5004") is None
    assert all(value is not None for value in module.CANDIDATE_CROSSWALKS.values())
