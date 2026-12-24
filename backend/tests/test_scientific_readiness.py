from app.scientific_readiness import build_readiness_report


def _plan():
    return {"source_inventory": [{"id": "NOAA_CPC_DAILY_TELECONNECTIONS", "runtime_keys": ["noaa_cpc_daily_teleconnections"], "implementation": "IMPLEMENTED"}], "work_queue": []}


def _backtest(n=0, provenance=False, achieved=False):
    state = {"achieved": achieved, "reason": "fixture"}
    return {"result": {"status": "NO_EVALUABLE" if n == 0 else "SCORED", "n_pairs": n}, "min_pairs": 30, "provenance": {"ok": provenance}, "states": {"CALIBRATED": state, "SEALED_OOS_EVALUATED": state, "VALIDATED_FOR_SCOPE": state}}


def test_registry_entry_does_not_count_as_runtime_ingestion():
    report = build_readiness_report(_plan(), {"continuous_feeds": [], "table_counts": {}, "nwp_runs_by_model": []}, _backtest())
    source = report["sources"]["NOAA_CPC_DAILY_TELECONNECTIONS"]
    assert source["implementation"] == "IMPLEMENTED"
    assert source["runtime"]["noaa_cpc_daily_teleconnections"]["runtime_state"] == "NO_RUNTIME_RECORD"
    assert report["gates"]["TROPOSPHERIC_TELECONNECTION_ARCHIVE"]["status"] == "BLOCKED"


def test_online_status_without_durable_payload_and_hash_is_not_verified():
    feed = {"source": "noaa_cpc_daily_teleconnections", "status": "ONLINE", "last_success_at": "2026-12-24T00:00:00Z", "payload_json": {"values": [1]}, "extra_json": {}}
    report = build_readiness_report(_plan(), {"continuous_feeds": [feed], "table_counts": {}, "nwp_runs_by_model": []}, _backtest())
    runtime = report["sources"]["NOAA_CPC_DAILY_TELECONNECTIONS"]["runtime"]["noaa_cpc_daily_teleconnections"]
    assert runtime["runtime_verified"] is False


def test_forecast_runs_without_independent_observations_do_not_pass_data_gate():
    runtime = {"continuous_feeds": [], "table_counts": {"nwp_forecast_run": 6, "nwp_forecast_value": 1116, "normalized_observation": 0}, "nwp_runs_by_model": [{"runs": 6}]}
    report = build_readiness_report(_plan(), runtime, _backtest())
    assert report["gates"]["METEOROLOGY_FORECAST_INGESTION"]["status"] == "PARTIAL"
    assert report["gates"]["INDEPENDENT_METEOROLOGICAL_OBSERVATIONS"]["status"] == "BLOCKED"
    assert report["overall_status"] == "SCIENTIFIC_VALIDATION_BLOCKED"


def test_bulletin_does_not_become_avalanche_event_training_labels():
    feed = {"source": "aragon_avalanche_bulletin", "status": "ONLINE", "last_success_at": "2026-12-24T00:00:00Z", "payload_json": {"bulletin_count": 1}, "extra_json": {"bulletin_count": 1}}
    report = build_readiness_report(_plan(), {"continuous_feeds": [feed], "table_counts": {}, "nwp_runs_by_model": []}, _backtest())
    assert report["gates"]["AVALANCHE_BULLETIN_ACQUISITION"]["status"] == "PARTIAL"
    assert report["gates"]["AVALANCHE_PREDICTION"]["status"] == "BLOCKED"


def test_mislabelled_validation_artifact_cannot_override_missing_pairs():
    report = build_readiness_report(_plan(), {"continuous_feeds": [], "table_counts": {}, "nwp_runs_by_model": []}, _backtest(achieved=True))
    assert report["overall_status"] == "SCIENTIFIC_VALIDATION_BLOCKED"



def test_noaa_cpc_runtime_requires_all_three_archived_series_hashes():
    indices = {
        name: {"payload_sha256": (str(index + 1) * 64), "count": 1,
               "values": [{"date": "2026-12-22", "value": 0.1}]}
        for index, name in enumerate(("AO", "NAO", "PNA"))
    }
    feed = {
        "source": "noaa_cpc_daily_teleconnections",
        "status": "ONLINE",
        "last_success_at": "2026-12-24T22:08:18Z",
        "payload_json": {"indices": indices},
        "extra_json": {"indices": ["AO", "NAO", "PNA"]},
    }
    report = build_readiness_report(
        _plan(), {"continuous_feeds": [feed], "table_counts": {}, "nwp_runs_by_model": []},
        _backtest(),
    )
    runtime = report["sources"]["NOAA_CPC_DAILY_TELECONNECTIONS"]["runtime"]["noaa_cpc_daily_teleconnections"]
    assert runtime["runtime_verified"] is True
    assert runtime["payload_sha256_present"] is True
    assert report["gates"]["TROPOSPHERIC_TELECONNECTION_ARCHIVE"]["status"] == "PARTIAL"
