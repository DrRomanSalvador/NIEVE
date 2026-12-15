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
    assert feb["Espelunciecha"]["observation_status"] == "DISAPPEARED"


def test_erhin_disappeared_stake_is_not_coerced_to_zero(monkeypatch, tmp_path):
    import app.erhin_field_campaigns as module

    payload = load_erhin_field_campaigns()
    payload["campaigns"][0]["observations"][0]["snow_depth_cm"] = 0
    payload["campaigns"][0]["observations"][0]["source_value_cm"] = -10
    payload["campaigns"][0]["observations"][0]["observation_status"] = "DISAPPEARED"
    path = tmp_path / "erhin.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    monkeypatch.setattr(module, "DATASET_PATH", path)
    with pytest.raises(RuntimeError, match="disappeared_marker_invalid"):
        module.load_erhin_field_campaigns()


def test_erhin_campaign_filter_preserves_source_provenance():
    payload = load_erhin_field_campaigns()
    summary = erhin_field_campaign_summary(payload, basin="Gállego")
    assert "MITECO_ERHIN_FIELD_CAMPAIGN_2013_2014" == summary["source_id"]
    assert summary["source_status"] == "PROVISIONAL_SUBJECT_TO_REVIEW"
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


def test_erhin_station_codes_and_original_names_are_preserved_without_invented_conflicts():
    payload = load_erhin_field_campaigns()
    summary = erhin_field_campaign_summary(payload)
    feb = {row["station_code"]: row for row in summary["campaigns"][0]["observations"]}
    assert feb["5004"]["station_name"] == "Izas"
    assert feb["5004"]["elevation_m"] == 2080
    assert feb["6004"]["station_name"] == "Cuvillas"
    assert feb["6004"]["elevation_m"] == 1700
    assert "source_conflict" not in feb["5004"]
    assert "name_conflict" not in feb["6004"]
