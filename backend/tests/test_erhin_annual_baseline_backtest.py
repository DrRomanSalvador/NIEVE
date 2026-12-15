import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "backtest_erhin_annual_accumulation_baseline.py"
SPEC = importlib.util.spec_from_file_location("erhin_baseline_backtest", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def test_erhin_baseline_backtest_has_strict_temporal_and_spatial_holdouts():
    import json
    data_path = SCRIPT.parents[1] / "data" / "erhin_published_annual_accumulation_2008_2013.json"
    data = json.loads(data_path.read_text(encoding="utf-8"))
    report = MODULE.run_backtest(data)
    assert report["temporal_rolling_origin"]["metrics"]["n"] == 20
    assert report["spatial_leave_one_station_out"]["metrics"]["n"] == 60
    assert report["combined_spatiotemporal_holdout"]["metrics"]["n"] == 20
    for case in report["temporal_rolling_origin"]["cases"]:
        assert max(case["train_years"]) < case["year"]
    for case in report["combined_spatiotemporal_holdout"]["cases"]:
        assert case["station_id"] not in case["neighbor_station_ids"]
        assert max(case["train_years"]) < case["year"]
    assert "not an advance forecast" in report["interpretation"][1]


def test_erhin_baseline_is_not_mislabeled_as_snowpack_forecast_skill():
    import json
    data_path = SCRIPT.parents[1] / "data" / "erhin_published_annual_accumulation_2008_2013.json"
    report = MODULE.run_backtest(json.loads(data_path.read_text(encoding="utf-8")))
    assert "No archived ECMWF forecast is paired" in report["interpretation"][3]
    assert "Do not calibrate" in report["interpretation"][5]
