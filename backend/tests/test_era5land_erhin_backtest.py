import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "backtest_era5land_erhin.py"
SPEC = importlib.util.spec_from_file_location("era5land_erhin_backtest", SCRIPT)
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
                "coverage_fraction": 1.0,
                "eligible": True,
            })
    return cases


def test_era5land_hindcast_splits_exclude_target_year_and_station():
    report = MODULE.run_splits(_test_only_cases())
    assert report["status"] == "REANALYSIS_HINDCAST_OOS_COMPLETED"
    temporal = report["temporal_forward_oos"]["folds"]
    spatial = report["spatial_leave_one_station_out"]["folds"]
    combined = report["combined_spatiotemporal_oos"]["folds"]
    assert sum(fold["test_cases"] for fold in temporal) == 20
    assert sum(fold["test_cases"] for fold in spatial) == 60
    assert sum(fold["test_cases"] for fold in combined) == 20
    for fold in temporal:
        target_year = int(fold["split"].split("_")[-1])
        assert max(fold["training_scope"]["years"]) < target_year
        assert {case["year"] for case in fold["raw_era5_land"]["cases"]} == {target_year}
    for fold in spatial:
        heldout = fold["split"].rsplit("_", 1)[-1]
        assert heldout not in fold["training_scope"]["station_ids"]
        assert {case["station_id"] for case in fold["raw_era5_land"]["cases"]} == {heldout}
    for fold in combined:
        year, station = fold["split"].removeprefix("combined_").split("_", 1)
        assert max(fold["training_scope"]["years"]) < int(year)
        assert station not in fold["training_scope"]["station_ids"]
        assert all(case["year"] == int(year) and case["station_id"] == station
                   for case in fold["raw_era5_land"]["cases"])


def test_era5land_hindcast_blocks_incomplete_coverage_without_zero_imputation():
    cases = _test_only_cases()
    cases[0]["eligible"] = False
    report = MODULE.run_splits(cases)
    assert report["status"] == "BLOCKED_INCOMPLETE_REANALYSIS_COVERAGE"
    assert report["eligible_cases"] == 59
    assert report["expected_cases"] == 60
