"""Unit tests. ALL data here is SYNTHETIC_TEST_FIXTURE built in-memory under tmp_path.

Nothing below is an observation, a forecast, or a product metric; the values only
exercise code paths. They are never written to docs/ or reported as results.
"""
import json
from datetime import datetime, timedelta, timezone

import pytest

from scripts.independent_backtest import importers, joins, metrics, runner, splits
from scripts.independent_backtest.schema import (
    SchemaError, parse_time_utc, sha256_bytes, to_canonical_unit, to_wgs84,
)

UTC = timezone.utc
T0 = datetime(2030, 1, 1, tzinfo=UTC)  # far-future date: cannot be mistaken for real data


def _prov(**extra):
    base = {"source_id": "TEST_SOURCE", "source_url": "https://example.invalid/test", "retrieved_at_utc": "2030-01-01T00:00:00Z",
            "license": "TEST-ONLY", "sha256": None}
    base.update(extra)
    return base


def _write(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def _meta_for(path, **extra):
    m = _prov(sha256=sha256_bytes(path.read_bytes()), **extra)
    return m


def build_case(tmp_path, n_stations=4, n_days=12, fc_archived_offset_h=2, fc_published_offset_h=1, model="TEST_NWP"):
    stations = [{"station_id": f"S{i}", "lon": -0.30 + 0.01 * i, "lat": 42.75, "crs": "EPSG:4326", "elevation_m": 1800 + 100 * i,
                 "resort": "TEST_RESORT"} for i in range(n_stations)]
    sp = _write(tmp_path, "stations.json", json.dumps(stations))
    obs_rows, fc_rows = ["station_id,timestamp,value,qc"], []
    for i in range(n_stations):
        for d in range(n_days):
            init = T0 + timedelta(days=d)
            valid = init + timedelta(hours=24)
            obs = 50 + i + d
            obs_rows.append(f"S{i},{valid.isoformat()},{obs},OK")
            fc_rows.append(json.dumps({"model_id": model, "init_time_utc": init.isoformat(), "lead_hours": 24,
                                       "valid_time_utc": valid.isoformat(), "station_id": f"S{i}", "lat": 42.75,
                                       "lon": -0.30 + 0.01 * i, "crs": "EPSG:4326", "elevation_m": 1800 + 100 * i,
                                       "variable": "snow_depth", "unit": "cm", "member_id": "deterministic", "value": obs + 2,
                                       "published_at_utc": (init + timedelta(hours=fc_published_offset_h)).isoformat(),
                                       "archived_at_utc": (init + timedelta(hours=fc_archived_offset_h)).isoformat()}))
    op = _write(tmp_path, "obs.csv", "\n".join(obs_rows))
    fp = _write(tmp_path, "fc.jsonl", "\n".join(fc_rows))
    om = _meta_for(op, variable="snow_depth", unit="cm", timezone="UTC", observation_kind="in_situ_observation")
    fm = _meta_for(fp, forecast_kind="nwp_forecast", model_id=model)
    return sp, (op, om), (fp, fm)


# ---- absence of data -------------------------------------------------------
def test_no_inputs_is_no_evaluable_with_blockers():
    rep = runner.run()
    assert rep["result"]["status"] == "NO_EVALUABLE" and rep["result"]["n_pairs"] == 0
    codes = {b["code"] for b in rep["blockers"]}
    assert {"NO_OBSERVATIONS_PROVIDED", "NO_FORECAST_ARCHIVE_PROVIDED", "NO_COMPATIBLE_FORECAST_OBSERVATION_PAIRS"} <= codes
    assert rep["states"]["IMPLEMENTED"]["achieved"] is True
    for s in ("DATA_READY", "PRECALIBRATION_BACKTESTED", "CALIBRATED", "SEALED_OOS_EVALUATED", "VALIDATED_FOR_SCOPE"):
        assert rep["states"][s]["achieved"] is False and rep["states"][s]["status"] == "BLOCKED"
    assert rep["empirical_claims"] == {"precalibration_metrics": False, "calibrated": False, "sealed_oos": False, "validated_for_scope": False}
    assert len(rep["report_sha256"]) == 64


def test_cli_writes_reports_and_no_evaluable(tmp_path):
    assert runner.main(["--out-dir", str(tmp_path)]) == 0
    data = json.loads((tmp_path / "independent_backtest_report.json").read_text())
    assert data["result"]["status"] == "NO_EVALUABLE"
    assert "NO_EVALUABLE" in (tmp_path / "independent_backtest_report.md").read_text()


def test_report_hash_is_deterministic():
    a = runner.run(generated_at="x"); b = runner.run(generated_at="y")
    assert a["report_sha256"] == b["report_sha256"]


# ---- happy path (synthetic) ------------------------------------------------
def test_full_pipeline_on_synthetic_fixture(tmp_path):
    sp, obs, fc = build_case(tmp_path)
    rep = runner.run(stations_path=sp, observations=obs, forecasts=fc)
    # Synthetic fixtures can exercise the metric path but must never become
    # empirical backtest evidence, regardless of self-declared sidecar fields.
    assert rep["result"]["status"] == "UNVERIFIED_INPUTS_DESCRIPTIVE_ONLY"
    assert rep["result"]["n_pairs"] == 48
    assert rep["states"]["DATA_READY"]["status"] == "BLOCKED"
    assert rep["states"]["PRECALIBRATION_BACKTESTED"]["status"] == "BLOCKED"
    assert rep["empirical_claims"]["precalibration_metrics"] is False
    assert any(b["code"] == "SOURCE_NOT_IN_TRUSTED_REGISTRY" for b in rep["blockers"])
    o = rep["result"]["per_model"]["TEST_NWP"]["overall"]
    assert o["n"] == 48 and o["mae"] == pytest.approx(2.0) and o["bias"] == pytest.approx(2.0) and o["rmse"] == pytest.approx(2.0)
    assert o["mae_ci95"] is None  # only four station clusters; CI correctly withheld
    # still never calibrated / validated
    assert rep["states"]["CALIBRATED"]["achieved"] is False and rep["states"]["VALIDATED_FOR_SCOPE"]["achieved"] is False
    assert rep["result"]["per_model"]["TEST_NWP"]["skill_vs_baseline"]["status"] == "NO_EVALUABLE"
    assert len(rep["result"]["per_model"]["TEST_NWP"]["leave_one_station_out"]) == 4
    assert rep["result"]["per_model"]["TEST_NWP"]["aggregates"]["lead_hours"]["24"]["n"] == 48




def test_user_declared_metadata_cannot_self_attest_as_trusted_source(tmp_path):
    sp, obs, fc = build_case(tmp_path)
    # Even plausible-looking URLs/licence labels and matching file hashes do
    # not attest that a source was reviewed or that the rows are in-situ/NWP.
    om = dict(obs[1], source_id="OFFICIAL_SAIH", source_url="https://www.chebro.es/datos",
              license="Open Government Licence")
    fm = dict(fc[1], source_id="OFFICIAL_ECMWF", source_url="https://www.ecmwf.int/",
              license="CC-BY-4.0")
    rep = runner.run(stations_path=sp, observations=(obs[0], om), forecasts=(fc[0], fm))
    assert rep["result"]["status"] == "UNVERIFIED_INPUTS_DESCRIPTIVE_ONLY"
    assert rep["states"]["DATA_READY"]["achieved"] is False
    assert rep["empirical_claims"]["precalibration_metrics"] is False

def test_data_ready_requires_minimum_station_diversity(tmp_path):
    sp, obs, fc = build_case(tmp_path, n_stations=1, n_days=30)
    rep = runner.run(stations_path=sp, observations=obs, forecasts=fc)
    assert rep["result"]["status"] == "NO_EVALUABLE"
    assert any(b["code"] == "INSUFFICIENT_STATION_DIVERSITY" for b in rep["blockers"])
    assert rep["states"]["DATA_READY"]["status"] == "BLOCKED"


def test_precalibration_backtest_requires_a_temporal_holdout(tmp_path):
    sp, obs, fc = build_case(tmp_path, n_stations=30, n_days=1)
    rep = runner.run(stations_path=sp, observations=obs, forecasts=fc)
    assert rep["result"]["status"] == "DESCRIPTIVE_ONLY_NO_TEMPORAL_HOLDOUT"
    assert rep["states"]["DATA_READY"]["achieved"] is False
    assert rep["states"]["PRECALIBRATION_BACKTESTED"]["achieved"] is False
    assert any(b["code"] == "NO_ROLLING_ORIGIN_FOLDS" for b in rep["blockers"])

def test_below_min_pairs_not_evaluable(tmp_path):
    sp, obs, fc = build_case(tmp_path, n_stations=2, n_days=3)
    rep = runner.run(stations_path=sp, observations=obs, forecasts=fc)
    assert rep["result"]["status"] == "NO_EVALUABLE" and rep["result"]["n_pairs"] == 6
    assert any(b["code"] == "PAIRS_BELOW_MINIMUM" for b in rep["blockers"])
    assert rep["states"]["DATA_READY"]["achieved"] is False


def test_skill_requires_common_keys_and_n(tmp_path):
    sp, obs, fc = build_case(tmp_path, model="TEST_NWP")
    stations, _ = importers.load_stations(sp)
    f = importers.load_forecast_archive(*fc).records
    o = importers.load_observations(*obs).records
    pairs, _ = joins.join_pairs(f, o, stations)
    base = [joins.Pair(**{**p.__dict__, "model_id": "BASE", "forecast": p.forecast + 5}) for p in pairs]
    sk = metrics.skill_vs_baseline(pairs, base)
    assert sk["status"] == "EVALUATED" and sk["mae_skill"] == pytest.approx(1 - 2 / 7)
    assert metrics.skill_vs_baseline(pairs, base[:5])["status"] == "NO_EVALUABLE"


def test_uncertainty_withheld_for_small_n(tmp_path):
    sp, obs, fc = build_case(tmp_path, n_stations=2, n_days=3)
    stations, _ = importers.load_stations(sp)
    pairs, _ = joins.join_pairs(importers.load_forecast_archive(*fc).records, importers.load_observations(*obs).records, stations)
    m = metrics.basic(pairs)
    assert m["n"] == 6 and m["mae_ci95"] is None


# ---- leakage ---------------------------------------------------------------
def test_forecast_archive_captured_after_observation_availability_is_excluded(tmp_path):
    sp, obs, fc = build_case(tmp_path, fc_archived_offset_h=30)  # captured after valid/observation time
    stations, _ = importers.load_stations(sp)
    pairs, excl = joins.join_pairs(importers.load_forecast_archive(*fc).records, importers.load_observations(*obs).records, stations)
    assert pairs == [] and {e["code"] for e in excl} == {"ARCHIVE_NOT_CAPTURED_BEFORE_OBSERVATION"}


def test_rolling_origin_has_no_temporal_leakage(tmp_path):
    sp, obs, fc = build_case(tmp_path)
    stations, _ = importers.load_stations(sp)
    pairs, _ = joins.join_pairs(importers.load_forecast_archive(*fc).records, importers.load_observations(*obs).records, stations)
    folds = splits.rolling_origin(pairs, n_folds=3, min_train_pairs=4)
    assert folds
    for f in folds:
        assert max(p.valid_time for p in f["train"]) < min(p.init_time for p in f["test"])


def test_temporal_leakage_assertion_triggers(tmp_path):
    sp, obs, fc = build_case(tmp_path)
    stations, _ = importers.load_stations(sp)
    pairs, _ = joins.join_pairs(importers.load_forecast_archive(*fc).records, importers.load_observations(*obs).records, stations)
    ordered = sorted(pairs, key=lambda p: p.init_time)
    with pytest.raises(splits.LeakageError):
        splits.assert_no_temporal_leakage(ordered[-4:], ordered[:4])


def test_loso_and_frozen_holdout_disjoint_and_tamper_detected(tmp_path):
    sp, obs, fc = build_case(tmp_path)
    stations, _ = importers.load_stations(sp)
    pairs, _ = joins.join_pairs(importers.load_forecast_archive(*fc).records, importers.load_observations(*obs).records, stations)
    for f in splits.leave_one_station_out(pairs):
        assert f["held_out_station"] not in {p.station_id for p in f["train"]}
    man = splits.freeze_spatial_holdout([f"S{i}" for i in range(4)], ["S3"])
    train, test = splits.spatial_holdout(pairs, man)
    assert {p.station_id for p in test} == {"S3"} and "S3" not in {p.station_id for p in train}
    man["holdout_stations"] = ["S0"]
    with pytest.raises(splits.LeakageError):
        splits.spatial_holdout(pairs, man)
    with pytest.raises(ValueError):
        splits.freeze_spatial_holdout(["S0"], ["ZZ"])


def test_reanalysis_and_non_forecast_sources_refused(tmp_path):
    sp, obs, fc = build_case(tmp_path, model="CERRA_reanalysis")
    res = importers.load_forecast_archive(*fc)
    assert res.records == [] and any("SOURCE_NOT_OPERATIONAL" in p for p in res.provenance_problems)
    sp, obs, fc = build_case(tmp_path, model="TEST_NWP")
    bad_meta = dict(fc[1], forecast_kind="reanalysis")
    assert "FORECAST_KIND_NOT_NWP_FORECAST" in importers.load_forecast_archive(fc[0], bad_meta).provenance_problems
    bad_obs = dict(obs[1], observation_kind="synthetic_demo")
    assert "OBSERVATION_KIND_NOT_IN_SITU" in importers.load_observations(obs[0], bad_obs).provenance_problems
    bad_src = dict(obs[1], source_id="ERA5_annual_aggregate")
    assert any("SOURCE_NOT_OPERATIONAL" in p for p in importers.load_observations(obs[0], bad_src).provenance_problems)


def test_model_name_in_record_that_is_reanalysis_rejected(tmp_path):
    p = _write(tmp_path, "f.jsonl", json.dumps({"model_id": "ERA5", "init_time_utc": "2030-01-01T00:00:00Z", "lead_hours": 24,
               "valid_time_utc": "2030-01-02T00:00:00Z", "station_id": "S0", "lat": 1, "lon": 1, "crs": "EPSG:4326",
               "variable": "snow_depth", "unit": "cm", "value": 1, "published_at_utc": "2030-01-01T01:00:00Z", "archived_at_utc": "2030-01-01T02:00:00Z"}))
    res = importers.load_forecast_archive(p, _meta_for(p, forecast_kind="nwp_forecast"))
    assert res.records == [] and res.rejections[0]["code"].startswith("MODEL_NOT_A_FORECAST")


def test_provenance_hash_mismatch_and_missing_fields(tmp_path):
    sp, obs, fc = build_case(tmp_path)
    assert "PROVENANCE_SHA256_MISMATCH" in importers.load_observations(obs[0], dict(obs[1], sha256="0" * 64)).provenance_problems
    m = dict(obs[1]); m.pop("license")
    res = importers.load_observations(obs[0], m)
    assert "PROVENANCE_MISSING:license" in res.provenance_problems and res.records == []


# ---- CRS / units / timezone -----------------------------------------------
def test_time_rules():
    assert parse_time_utc("2030-01-01T12:00:00+01:00") == datetime(2030, 1, 1, 11, tzinfo=UTC)
    assert parse_time_utc("2030-07-01T12:00:00", "Europe/Madrid") == datetime(2030, 7, 1, 10, tzinfo=UTC)  # CEST
    with pytest.raises(SchemaError, match="TIMEZONE_MISSING"):
        parse_time_utc("2030-01-01T12:00:00")
    with pytest.raises(SchemaError, match="TIMEZONE_UNKNOWN"):
        parse_time_utc("2030-01-01T12:00:00", "Mars/Olympus")
    with pytest.raises(SchemaError, match="TIMEZONE_AMBIGUOUS_LOCAL"):
        parse_time_utc("2026-10-25T02:30:00", "Europe/Madrid")
    with pytest.raises(SchemaError, match="TIMEZONE_NONEXISTENT_LOCAL"):
        parse_time_utc("2026-03-29T02:30:00", "Europe/Madrid")


def test_unit_rules():
    assert to_canonical_unit("snow_depth", 1.5, "m") == pytest.approx(150)
    assert to_canonical_unit("temperature_2m", 273.15, "K") == pytest.approx(0)
    with pytest.raises(SchemaError, match="UNIT_INVALID"):
        to_canonical_unit("snow_depth", 1, "inch")
    with pytest.raises(SchemaError, match="VARIABLE_UNKNOWN"):
        to_canonical_unit("vibes", 1, "cm")
    with pytest.raises(SchemaError, match="VALUE_NOT_FINITE"):
        to_canonical_unit("snow_depth", "nan", "cm")


def test_crs_rules():
    lat, lon = to_wgs84(-0.3, 42.75, "EPSG:4258")
    assert lat == pytest.approx(42.75, abs=1e-4) and lon == pytest.approx(-0.3, abs=1e-4)
    x, y = 700000.0, 4740000.0  # UTM30N ETRS89 (EPSG:25830)
    lat, lon = to_wgs84(x, y, "EPSG:25830")
    assert 42 < lat < 43.5 and -1.5 < lon < 0.5
    with pytest.raises(SchemaError, match="CRS_MISSING"):
        to_wgs84(1, 1, None)
    with pytest.raises(SchemaError, match="CRS_UNKNOWN"):
        to_wgs84(1, 1, "EPSG:99999999")
    # swapping axes (lat as x) must not silently pass for geographic CRS out of range
    with pytest.raises(SchemaError, match="COORDINATES_OUT_OF_RANGE"):
        to_wgs84(95.0, 200.0, "EPSG:4326")


def test_naive_timestamp_without_timezone_rejected_in_observations(tmp_path):
    p = _write(tmp_path, "o.csv", "station_id,timestamp,value,qc\nS0,2030-01-01T00:00:00,5,OK\n")
    res = importers.load_observations(p, _meta_for(p, variable="snow_depth", unit="cm", observation_kind="in_situ_observation"))
    assert res.records == [] and res.rejections[0]["code"].startswith("TIMEZONE_MISSING")


def test_qc_failures_rejected(tmp_path):
    p = _write(tmp_path, "o.csv", "station_id,timestamp,value,qc\nS0,2030-01-01T00:00:00Z,5,BAD\nS0,2030-01-02T00:00:00Z,6,OK\n")
    res = importers.load_observations(p, _meta_for(p, variable="snow_depth", unit="cm", observation_kind="in_situ_observation"))
    assert len(res.records) == 1 and res.rejections[0]["code"] == "QC_NOT_OK:BAD"


# ---- duplicates / ambiguity / tolerance ------------------------------------
def _fc(**kw):
    d = dict(model_id="M", source_id="S", init_time=T0, lead_hours=24.0, valid_time=T0 + timedelta(hours=24), station_id="S0",
             lat=42.75, lon=-0.3, elevation_m=1800.0, variable="snow_depth", member_id="deterministic", value=10.0,
             archived_at=T0 + timedelta(hours=2), record_sha256="", published_at=T0 + timedelta(hours=1))
    d.update(kw)
    return joins.ForecastRecord(**d)


def _ob(**kw):
    d = dict(station_id="S0", variable="snow_depth", valid_time=T0 + timedelta(hours=24), value=9.0, qc_flag="OK", source_id="O")
    d.update(kw)
    return joins.Observation(**d)


def _st(**kw):
    d = dict(station_id="S0", lat=42.75, lon=-0.3, elevation_m=1800.0, resort="R")
    d.update(kw)
    return joins.Station(**d)


def test_identical_duplicates_collapse_conflicts_excluded():
    pairs, excl = joins.join_pairs([_fc(), _fc()], [_ob(), _ob()], [_st()])
    assert len(pairs) == 1 and pairs[0].n_members == 1
    assert {e["code"] for e in excl} == {"DUPLICATE_IDENTICAL_COLLAPSED"}
    pairs, excl = joins.join_pairs([_fc(), _fc(value=11.0)], [_ob()], [_st()])
    assert pairs == [] and any(e["code"] == "AMBIGUOUS_FORECAST_CONFLICTING_DUPLICATES" for e in excl)
    pairs, excl = joins.join_pairs([_fc()], [_ob(), _ob(value=99.0)], [_st()])
    assert pairs == [] and any(e["code"] == "AMBIGUOUS_OBSERVATION" for e in excl)



def test_same_value_forecast_duplicate_with_conflicting_location_is_excluded():
    pairs, excl = joins.join_pairs([_fc(), _fc(lon=-0.25)], [_ob()], [_st()])
    assert pairs == []
    assert any(e["code"] == "AMBIGUOUS_FORECAST_CONFLICTING_DUPLICATES" for e in excl)


def test_forecast_archived_exactly_at_valid_time_is_excluded():
    f = _fc(published_at=T0 + timedelta(hours=24), archived_at=T0 + timedelta(hours=24))
    pairs, excl = joins.join_pairs([f], [_ob()], [_st()])
    assert pairs == []
    assert any(e["code"] == "FORECAST_NOT_AVAILABLE_BEFORE_OBSERVATION" for e in excl)


def test_delayed_observation_availability_is_used_for_leakage_gate():
    f = _fc(published_at=T0 + timedelta(hours=1), archived_at=T0 + timedelta(hours=24, minutes=30))
    o = _ob(available_at=T0 + timedelta(hours=25))
    pairs, excl = joins.join_pairs([f], [o], [_st()])
    assert len(pairs) == 1 and not excl


def test_forecast_archive_capture_at_observation_availability_is_excluded():
    f = _fc(published_at=T0 + timedelta(hours=1), archived_at=T0 + timedelta(hours=25))
    o = _ob(available_at=T0 + timedelta(hours=25))
    pairs, excl = joins.join_pairs([f], [o], [_st()])
    assert pairs == []
    assert any(e["code"] == "ARCHIVE_NOT_CAPTURED_BEFORE_OBSERVATION" for e in excl)


def test_station_cluster_bootstrap_preserves_station_series_and_requires_clusters():
    pairs = []
    for station in range(10):
        for day in range(3):
            pairs.append(joins.Pair("M", f"S{station}", "R", 1800.0, "snow_depth",
                                    T0 + timedelta(days=day), T0 + timedelta(days=day, hours=24),
                                    24.0, float(day + station), float(day), 1, 0.0))
    result = metrics.basic(pairs, n_boot=100)
    assert result["n"] == 30
    assert result["n_station_clusters"] == 10
    assert result["mae_ci95"] is not None
    assert result["ci_method"].startswith("station-cluster bootstrap")
    withheld = metrics.basic(pairs[:6], n_boot=100)
    assert withheld["mae_ci95"] is None


def test_invalid_join_tolerances_are_rejected():
    with pytest.raises(ValueError, match="max_distance_m"):
        joins.JoinConfig(max_distance_m=0)
    with pytest.raises(ValueError, match="max_elevation_diff_m"):
        joins.JoinConfig(max_elevation_diff_m=-1)
    with pytest.raises(ValueError, match="time_tolerance_s"):
        joins.JoinConfig(time_tolerance_s=-1)


def test_same_value_observation_duplicate_with_conflicting_provenance_is_ambiguous():
    pairs, excl = joins.join_pairs([_fc()], [_ob(), _ob(source_id="OTHER")], [_st()])
    assert pairs == []
    assert any(e["code"] == "AMBIGUOUS_OBSERVATION" for e in excl)


def test_observation_availability_before_valid_time_is_rejected(tmp_path):
    p = _write(tmp_path, "obs.csv", "station_id,timestamp,value,qc,available_at\n"
               "S0,2030-01-02T00:00:00Z,5,OK,2030-01-01T23:00:00Z\n")
    meta = _meta_for(p, variable="snow_depth", unit="cm", timezone="UTC", observation_kind="in_situ_observation")
    res = importers.load_observations(p, meta)
    assert res.records == []
    assert res.rejections[0]["code"] == "OBSERVATION_AVAILABLE_BEFORE_VALID_TIME"


def test_negative_snow_and_precipitation_values_are_rejected():
    with pytest.raises(SchemaError, match="VALUE_NEGATIVE_FOR_NONNEGATIVE_VARIABLE"):
        to_canonical_unit("snow_depth", -0.1, "cm")
    with pytest.raises(SchemaError, match="VALUE_NEGATIVE_FOR_NONNEGATIVE_VARIABLE"):
        to_canonical_unit("swe", -1, "mm")
    with pytest.raises(SchemaError, match="VALUE_NEGATIVE_FOR_NONNEGATIVE_VARIABLE"):
        to_canonical_unit("precipitation", -1, "mm")

def test_duplicate_station_registry_is_ambiguous():
    pairs, excl = joins.join_pairs([_fc()], [_ob()], [_st(), _st(lat=42.8)])
    assert pairs == [] and any(e["code"] == "AMBIGUOUS_STATION_REGISTRY_DUPLICATE_ID" for e in excl)


def test_no_proximity_only_join():
    # forecast labelled for another station id is never joined to a nearby station
    pairs, excl = joins.join_pairs([_fc(station_id="OTHER")], [_ob()], [_st()])
    assert pairs == [] and excl[0]["code"] == "STATION_NOT_IN_REGISTRY"


def test_spatial_and_elevation_tolerances():
    far = _fc(lat=42.80)  # ~5.5 km north
    assert joins.join_pairs([far], [_ob()], [_st()])[1][0]["code"] == "SPATIAL_TOLERANCE_EXCEEDED"
    assert len(joins.join_pairs([far], [_ob()], [_st()], joins.JoinConfig(max_distance_m=10000))[0]) == 1
    assert joins.join_pairs([_fc(elevation_m=2500.0)], [_ob()], [_st()])[1][0]["code"] == "ELEVATION_TOLERANCE_EXCEEDED"
    assert joins.join_pairs([_fc(elevation_m=None)], [_ob()], [_st()])[1][0]["code"] == "ELEVATION_MISSING"


def test_time_join_is_exact_and_leadtime_must_precede_valid():
    assert joins.join_pairs([_fc()], [_ob(valid_time=T0 + timedelta(hours=25))], [_st()])[1][0]["code"] == "NO_OBSERVATION_AT_VALID_TIME"
    bad = _fc(init_time=T0 + timedelta(hours=24))
    assert joins.join_pairs([bad], [_ob()], [_st()])[1][0]["code"] == "LEAKAGE_INIT_NOT_BEFORE_VALID"


def test_ensemble_members_averaged_with_member_count():
    fcs = [_fc(member_id=str(i), value=float(i)) for i in range(5)]
    pairs, _ = joins.join_pairs(fcs, [_ob()], [_st()])
    assert len(pairs) == 1 and pairs[0].n_members == 5 and pairs[0].forecast == pytest.approx(2.0)



def test_min_pairs_must_be_positive():
    with pytest.raises(ValueError, match="positive integer"):
        runner.run(min_pairs=0)
    with pytest.raises(ValueError, match="positive integer"):
        runner.run(min_pairs=-1)


def test_rolling_origin_rejects_invalid_fold_configuration(tmp_path):
    sp, obs, fc = build_case(tmp_path)
    stations, _ = importers.load_stations(sp)
    pairs, _ = joins.join_pairs(importers.load_forecast_archive(*fc).records,
                                importers.load_observations(*obs).records, stations)
    with pytest.raises(ValueError, match="positive integers"):
        splits.rolling_origin(pairs, n_folds=0)


def test_rolling_origin_skips_underpowered_test_folds(tmp_path):
    sp, obs, fc = build_case(tmp_path, n_stations=4, n_days=12)
    stations, _ = importers.load_stations(sp)
    pairs, _ = joins.join_pairs(importers.load_forecast_archive(*fc).records,
                                importers.load_observations(*obs).records, stations)
    assert splits.rolling_origin(pairs, n_folds=11) == []
    powered = splits.rolling_origin(pairs, n_folds=11, min_test_pairs=4, min_test_stations=4)
    assert powered
    assert all(len(f["test"]) >= 4 and len({p.station_id for p in f["test"]}) >= 4 for f in powered)

def test_lead_inconsistent_record_rejected(tmp_path):
    row = {"model_id": "M", "init_time_utc": "2030-01-01T00:00:00Z", "lead_hours": 12, "valid_time_utc": "2030-01-02T00:00:00Z",
           "station_id": "S0", "lat": 1, "lon": 1, "crs": "EPSG:4326", "variable": "snow_depth", "unit": "cm", "value": 1,
           "published_at_utc": "2030-01-01T01:00:00Z", "archived_at_utc": "2030-01-01T02:00:00Z"}
    p = _write(tmp_path, "f.jsonl", json.dumps(row))
    res = importers.load_forecast_archive(p, _meta_for(p, forecast_kind="nwp_forecast"))
    assert res.rejections[0]["code"] == "LEAD_INCONSISTENT"


def test_non_finite_forecast_lead_is_rejected(tmp_path):
    row = {"model_id": "M", "init_time_utc": "2030-01-01T00:00:00Z", "lead_hours": float("nan"),
           "valid_time_utc": "2030-01-02T00:00:00Z", "station_id": "S0", "lat": 1, "lon": 1,
           "crs": "EPSG:4326", "variable": "snow_depth", "unit": "cm", "value": 1,
           "published_at_utc": "2030-01-01T01:00:00Z", "archived_at_utc": "2030-01-01T02:00:00Z"}
    p = _write(tmp_path, "f.jsonl", json.dumps(row))
    res = importers.load_forecast_archive(p, _meta_for(p, forecast_kind="nwp_forecast"))
    assert res.records == [] and res.rejections[0]["code"] == "LEAD_NOT_FINITE"


# ---- source audit helpers (no network) ------------------------------------
def test_audit_zip_detects_altcha_gate_without_solving_it():
    import httpx
    from scripts.independent_backtest import audit_erhin_sources as aud

    def handler(request):
        return httpx.Response(200, headers={"content-type": "text/html"}, content=b"<altcha-widget></altcha-widget>")
    with httpx.Client(transport=httpx.MockTransport(handler)) as c:
        rec = aud.audit_zip(c, "x.zip", "t")
    assert rec["status"] == "DOWNLOAD_GATED" and rec["is_zip_magic"] is False and len(rec["sha256"]) == 64


def test_audit_zip_validates_real_zip_and_corruption():
    import io, zipfile
    import httpx
    from scripts.independent_backtest import audit_erhin_sources as aud
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("a.txt", "hello")
    good = buf.getvalue()
    bad = good[:-30]
    for body, status in ((good, "OK"), (bad, "ZIP_CORRUPT")):
        with httpx.Client(transport=httpx.MockTransport(lambda r, b=body: httpx.Response(200, content=b))) as c:
            assert aud.audit_zip(c, "x.zip", "t")["status"] == status
