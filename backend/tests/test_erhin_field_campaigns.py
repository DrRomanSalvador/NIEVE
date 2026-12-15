import json

import pytest

from app.erhin_field_campaigns import load_erhin_field_campaigns, erhin_field_campaign_summary


def test_erhin_2014_field_campaigns_include_formigal_panticosa_region_measured_sites():
    payload = load_erhin_field_campaigns()
    summary = erhin_field_campaign_summary(payload, basin="Gállego")
    assert len(summary["campaigns"]) == 2
    feb = {row["station_name"]: row for row in summary["campaigns"][0]["observations"]}
    mar = {row["station_name"]: row for row in summary["campaigns"][1]["observations"]}
    assert feb["Anayet"]["snow_depth_cm"] == 405
    assert mar["Anayet"]["snow_depth_cm"] == 405
    assert feb["Bachimaña"]["snow_depth_cm"] == 300
    assert mar["Bachimaña"]["snow_depth_cm"] == 330
    assert feb["Sabocos"]["snow_depth_cm"] == 190
    assert mar["Sabocos"]["snow_depth_cm"] == 200
    assert feb["Espelunciecha"]["snow_depth_cm"] is None
    assert feb["Espelunciecha"]["observation_status"] == "UNREAD"
    assert feb["Espelunciecha"]["source_value_cm"] == -10
    assert len(summary["campaigns"][0]["observations"]) == 11
    all_summary = erhin_field_campaign_summary(payload)
    all_feb = {row["station_name"]: row for row in all_summary["campaigns"][0]["observations"]}
    assert all_feb["Quimboa"]["relative_density"] == 0.43


def test_erhin_unread_stake_is_not_coerced_to_zero(monkeypatch, tmp_path):
    import app.erhin_field_campaigns as module

    payload = load_erhin_field_campaigns()
    payload["campaigns"][0]["observations"][0]["snow_depth_cm"] = 0
    payload["campaigns"][0]["observations"][0]["source_value_cm"] = -10
    payload["campaigns"][0]["observations"][0]["observation_status"] = "UNREAD"
    path = tmp_path / "erhin.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    monkeypatch.setattr(module, "DATASET_PATH", path)
    with pytest.raises(RuntimeError, match="unread_marker_invalid"):
        module.load_erhin_field_campaigns()


def test_erhin_campaign_filter_preserves_source_provenance():
    payload = load_erhin_field_campaigns()
    summary = erhin_field_campaign_summary(payload, basin="Gállego")
    assert "MITECO_ERHIN_FIELD_CAMPAIGN_2013_2014" == summary["source_id"]
    assert summary["source_status"] == "PROVISIONAL_SUBJECT_TO_REVIEW"
    assert len(summary["campaigns"][0]["observations"]) == 11
    assert len(summary["basin_summaries"]) == 2
    assert summary["units"]["snow_depth"] == "cm"
    assert summary["units"]["relative_density"] == "g/cm3"
    assert "individual ski pistes" in summary["notice"]


def test_erhin_api_endpoint_exposes_gallego_historical_campaigns():
    from fastapi.testclient import TestClient
    from app.main import app

    response = TestClient(app).get("/api/v1/observations/erhin/field-campaigns?basin=G%C3%A1llego")
    assert response.status_code == 200
    payload = response.json()
    assert payload["source_id"] == "MITECO_ERHIN_FIELD_CAMPAIGN_2013_2014"
    assert len(payload["campaigns"]) == 2
    assert any(row["station_name"] == "Anayet" for row in payload["campaigns"][0]["observations"])


def test_erhin_unfiltered_campaign_contains_all_22_target_basin_stations():
    payload = load_erhin_field_campaigns()
    summary = erhin_field_campaign_summary(payload)
    assert len(summary['campaigns'][0]['observations']) == 22
    assert len(summary['campaigns'][1]['observations']) == 22


def test_erhin_negative_codes_are_not_treated_as_depth_values(monkeypatch, tmp_path):
    import app.erhin_field_campaigns as module
    payload = load_erhin_field_campaigns()
    row = payload['campaigns'][0]['observations'][0]
    row['snow_depth_cm'] = None
    row['source_value_cm'] = -1
    row['observation_status'] = 'NO_SNOW_WITH_SNOW_ABOVE'
    path = tmp_path / 'erhin.json'
    path.write_text(json.dumps(payload), encoding='utf-8')
    monkeypatch.setattr(module, 'DATASET_PATH', path)
    assert module.load_erhin_field_campaigns()['campaigns'][0]['observations'][0]['observation_status'] == 'NO_SNOW_WITH_SNOW_ABOVE'


def test_erhin_zero_code_is_an_explicit_observation_not_missing(monkeypatch, tmp_path):
    import app.erhin_field_campaigns as module
    payload = load_erhin_field_campaigns()
    row = payload['campaigns'][0]['observations'][0]
    row['snow_depth_cm'] = 0
    row['source_value_cm'] = 0
    row['observation_status'] = 'NO_SNOW_AT_STAKE'
    path = tmp_path / 'erhin.json'
    path.write_text(json.dumps(payload), encoding='utf-8')
    monkeypatch.setattr(module, 'DATASET_PATH', path)
    assert module.load_erhin_field_campaigns()['campaigns'][0]['observations'][0]['snow_depth_cm'] == 0
