import hashlib
import json
from datetime import date, timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.operations_planning import (
    DemandObservation, PlanningPeriod, StaffingStandard,
    WorkforcePlanRequest, build_workforce_plan,
    build_workforce_data_quality, build_rolling_backtest, parse_demand_csv, router,
)


def _payload():
    target = date(2027, 1, 4)  # Monday
    history = [
        DemandObservation(day=target - timedelta(days=7 * n), resort="formigal", zone="Anayet",
                          activity="rental", visitors=value)
        for n, value in enumerate([100, 120, 140], start=1)
    ]
    return WorkforcePlanRequest(
        history=history,
        periods=[PlanningPeriod(day=target, resort="formigal", zone="Anayet", activity="rental")],
        staffing_standards=[StaffingStandard(
            resort="formigal", zone="Anayet", activity="rental",
            visitors_per_worker_per_shift=25, minimum_workers=2,
            shift_hours=8, loaded_hourly_cost_eur=18,
        )],
    )


def test_resort_is_a_strict_required_discriminator():
    with pytest.raises(ValidationError):
        DemandObservation(day=date(2026, 12, 7), resort="both",
                          zone="Anayet", activity="rental", visitors=100)
    with pytest.raises(ValidationError):
        PlanningPeriod(day=date(2026, 12, 7), resort="unknown",
                       zone="Anayet", activity="rental")
    with pytest.raises(ValidationError):
        StaffingStandard(resort="unknown", zone="Anayet", activity="rental",
                         visitors_per_worker_per_shift=25, shift_hours=8,
                         loaded_hourly_cost_eur=18)

def test_workforce_plan_uses_same_weekday_quantiles_and_costs():
    result = build_workforce_plan(_payload())
    period = result["periods"][0]
    assert result["status"] == "scenario_plan_available"
    assert result["validated_forecast"] is False
    assert period["status"] == "scenario_baseline_available"
    assert period["matching_history_count"] == 3
    assert period["expected_visitors"]["p10"] <= period["expected_visitors"]["p50"]
    assert period["expected_visitors"]["p50"] <= period["expected_visitors"]["p90"]
    assert period["staffing_recommendation"]["p50"] == 5
    assert period["loaded_shift_cost_eur"]["p50"] == 720


def test_workforce_plan_abstains_when_matching_history_is_insufficient():
    payload = _payload()
    payload.history = payload.history[:2]
    result = build_workforce_plan(payload)
    assert result["status"] == "abstained"
    assert result["periods"][0]["status"] == "insufficient_matching_history"
    assert result["periods"][0]["staffing_recommendation"] is None


def test_closed_and_capacity_censored_days_are_excluded():
    payload = _payload()
    target = payload.periods[0].day
    payload.history.extend([
        DemandObservation(day=target - timedelta(days=28), resort="formigal", zone="Anayet",
                          activity="rental", visitors=500, capacity=500),
        DemandObservation(day=target - timedelta(days=35), resort="formigal", zone="Anayet",
                          activity="rental", visitors=500, open=False),
    ])
    result = build_workforce_plan(payload)
    assert result["periods"][0]["matching_history_count"] == 3


def test_scenario_multiplier_is_explicit_and_bounded():
    payload = _payload()
    payload.periods[0].scenario_multiplier = 1.2
    result = build_workforce_plan(payload)
    period = result["periods"][0]
    assert period["scenario_multiplier_source"] == "client_supplied_assumption_not_weather_model"
    assert period["staffing_recommendation"]["p50"] == 6
    with pytest.raises(ValidationError):
        PlanningPeriod(day=date(2027, 1, 4), resort="formigal", zone="Anayet",
                       activity="rental", scenario_multiplier=2.0)


def test_missing_staffing_standard_does_not_invent_staffing():
    payload = _payload()
    payload.staffing_standards = [StaffingStandard(
        resort="formigal", zone="Portalet", activity="restaurant",
        visitors_per_worker_per_shift=20, minimum_workers=1,
        shift_hours=8, loaded_hourly_cost_eur=20,
    )]
    result = build_workforce_plan(payload)
    assert result["periods"][0]["status"] == "missing_staffing_standard"
    assert result["periods"][0]["staffing_recommendation"] is None


def test_data_quality_reports_duplicates_and_censored_rows_without_deduping():
    rows = [
        DemandObservation(day=date(2026, 12, 7), resort="formigal", zone="Anayet", activity="rental", visitors=100),
        DemandObservation(day=date(2026, 12, 7), resort="formigal", zone="Anayet", activity="rental", visitors=105),
        DemandObservation(day=date(2026, 12, 14), resort="formigal", zone="Anayet", activity="rental",
                          visitors=500, capacity=500),
        DemandObservation(day=date(2026, 12, 21), resort="formigal", zone="Anayet", activity="rental",
                          visitors=0, open=False),
    ]
    result = build_workforce_data_quality(rows)
    assert result["row_count"] == 4
    assert result["duplicate_key_count"] == 1
    assert result["capacity_censored_row_count"] == 1
    assert result["closed_row_count"] == 1
    assert result["usable_row_count"] == 2
    assert result["status"] == "review_required"


def test_rolling_backtest_is_chronological_and_skips_first_three_matching_days():
    mondays = [date(2026, 12, 7) + timedelta(days=7 * i) for i in range(5)]
    rows = [
        DemandObservation(day=day, resort="formigal", zone="Anayet", activity="rental", visitors=value)
        for day, value in zip(mondays, [100, 120, 140, 160, 180])
    ]
    result = build_rolling_backtest(rows)
    assert result["status"] == "backtest_completed_descriptive_only"
    assert result["prediction_count"] == 2
    assert result["skipped_insufficient_history"] == 3
    assert result["predictions"][0]["day"] == mondays[3].isoformat()
    assert result["predictions"][0]["training_rows"] == 3
    assert result["predictions"][1]["training_rows"] == 4
    assert result["metrics"]["mae_visitors"] >= 0
    assert "not evidence" in result["interpretation"]


def test_workforce_history_and_standards_are_isolated_by_resort():
    payload = _payload()
    target = payload.periods[0].day
    payload.history.extend([
        DemandObservation(day=target - timedelta(days=7 * n), resort="panticosa",
                          zone="Anayet", activity="rental", visitors=value)
        for n, value in enumerate([500, 600, 700], start=1)
    ])
    payload.periods.append(PlanningPeriod(
        day=target, resort="panticosa", zone="Anayet", activity="rental"
    ))
    payload.staffing_standards.append(StaffingStandard(
        resort="panticosa", zone="Anayet", activity="rental",
        visitors_per_worker_per_shift=25, minimum_workers=2,
        shift_hours=8, loaded_hourly_cost_eur=18,
    ))
    result = build_workforce_plan(payload)
    formigal, panticosa = result["periods"]
    assert formigal["resort"] == "formigal"
    assert formigal["matching_history_count"] == 3
    assert formigal["expected_visitors"]["p50"] == 120
    assert panticosa["resort"] == "panticosa"
    assert panticosa["matching_history_count"] == 3
    assert panticosa["expected_visitors"]["p50"] == 600


def test_rolling_backtest_never_uses_same_day_or_future_observations():
    target = date(2027, 1, 4)
    rows = [
        DemandObservation(day=target - timedelta(days=21), resort="formigal", zone="Anayet",
                          activity="rental", visitors=100),
        DemandObservation(day=target - timedelta(days=14), resort="formigal", zone="Anayet",
                          activity="rental", visitors=100),
        DemandObservation(day=target - timedelta(days=7), resort="formigal", zone="Anayet",
                          activity="rental", visitors=100),
        DemandObservation(day=target, resort="formigal", zone="Anayet", activity="rental", visitors=200),
        DemandObservation(day=target + timedelta(days=7), resort="formigal", zone="Anayet",
                          activity="rental", visitors=10000),
    ]
    result = build_rolling_backtest(rows)
    target_prediction = next(p for p in result["predictions"] if p["day"] == target.isoformat())
    assert target_prediction["p50"] == 100
    assert target_prediction["training_rows"] == 3



def test_csv_preview_accepts_explicit_schema_and_does_not_persist():
    raw = (
        "day,resort,zone,activity,visitors,open,capacity\n"
        "2026-12-01,formigal,Anayet,rental,120,true,300\n"
        "2026-12-02,formigal,Anayet,rental,0,false,300\n"
    ).encode()
    result = parse_demand_csv(raw)
    assert result["status"] == "ready_for_review"
    assert result["row_count"] == 2
    assert result["observations"][0]["visitors"] == 120
    assert result["observations"][1]["open"] is False
    assert result["persistence"] == "none"


def test_csv_preview_rejects_missing_open_column_instead_of_assuming_open():
    raw = "day,resort,zone,activity,visitors\n2026-12-01,formigal,Anayet,rental,120\n".encode()
    result = parse_demand_csv(raw)
    assert result["status"] == "rejected"
    assert result["errors"][0]["code"] == "invalid_headers"
    assert result["observations"] == []


def test_csv_preview_rejects_entire_file_on_any_invalid_row():
    raw = (
        "day,resort,zone,activity,visitors,open\n"
        "2026-12-01,formigal,Anayet,rental,120,true\n"
        "not-a-date,formigal,Anayet,rental,not-an-int,unknown\n"
    ).encode()
    result = parse_demand_csv(raw)
    assert result["status"] == "rejected"
    assert result["valid_rows_before_rejection"] == 1
    assert result["observations"] == []


def test_csv_preview_flags_duplicate_business_keys_for_review():
    raw = (
        "day,resort,zone,activity,visitors,open\n"
        "2026-12-01,formigal,Anayet,rental,120,true\n"
        "2026-12-01,formigal,Anayet,rental,125,true\n"
    ).encode()
    result = parse_demand_csv(raw)
    assert result["status"] == "review_required"
    assert result["data_quality"]["duplicate_key_count"] == 1



def test_workforce_plan_excludes_same_day_and_future_history():
    payload = _payload()
    target = payload.periods[0].day
    payload.history.extend([
        DemandObservation(day=target, resort="formigal", zone="Anayet", activity="rental", visitors=9000),
        DemandObservation(day=target + timedelta(days=7), resort="formigal", zone="Anayet",
                          activity="rental", visitors=10000),
    ])
    result = build_workforce_plan(payload)
    period = result["periods"][0]
    assert period["matching_history_count"] == 3
    assert period["expected_visitors"]["p50"] == 120


def test_rolling_backtest_output_is_independent_of_input_order():
    mondays = [date(2026, 12, 7) + timedelta(days=7 * i) for i in range(5)]
    rows = [
        DemandObservation(day=day, resort=resort, zone="Anayet",
                          activity="rental", visitors=value)
        for resort, values in (("panticosa", [1000, 1100, 1200, 1300, 1400]),
                               ("formigal", [100, 110, 120, 130, 140]))
        for day, value in zip(mondays, values)
    ]
    forward = build_rolling_backtest(rows)
    reversed_input = build_rolling_backtest(list(reversed(rows)))
    assert forward["predictions"] == reversed_input["predictions"]
    assert forward["metrics"] == reversed_input["metrics"]


def test_rolling_backtest_rejects_duplicate_business_keys():
    rows = [
        DemandObservation(day=date(2026, 12, 7), resort="formigal",
                          zone="Anayet", activity="rental", visitors=value)
        for value in (100, 120)
    ]
    result = build_rolling_backtest(rows)
    assert result["status"] == "duplicate_input_keys"
    assert result["duplicate_key_count"] == 1
    assert result["prediction_count"] == 0
    assert result["metrics"] is None
    assert result["predictions"] == []


def test_rolling_backtest_enforces_input_limit():
    rows = [
        DemandObservation(day=date(2020, 1, 6) + timedelta(days=7 * i),
                          resort="formigal", zone="Anayet", activity="rental", visitors=100)
        for i in range(5001)
    ]
    result = build_rolling_backtest(rows)
    assert result["status"] == "input_limit_exceeded"
    assert result["maximum_rows"] == 5000



def test_planning_rejects_duplicate_observation_keys():
    payload = _payload()
    payload.history.append(payload.history[0].model_copy())
    with pytest.raises(ValidationError, match="history must be unique"):
        WorkforcePlanRequest.model_validate(payload.model_dump())



def test_rolling_backtest_isolated_by_resort():
    mondays = [date(2026, 12, 7) + timedelta(days=7 * i) for i in range(5)]
    rows = [
        DemandObservation(day=day, resort=resort, zone="Anayet", activity="rental", visitors=value)
        for resort, values in (("formigal", [100, 100, 100, 200, 300]),
                               ("panticosa", [1000, 1000, 1000, 2000, 3000]))
        for day, value in zip(mondays, values)
    ]
    result = build_rolling_backtest(rows)
    forecasts = {(p["resort"], p["day"]): p for p in result["predictions"]}
    target = mondays[3].isoformat()
    assert forecasts[("formigal", target)]["p50"] == 100
    assert forecasts[("panticosa", target)]["p50"] == 1000


def test_data_quality_does_not_flag_same_business_key_across_different_resorts():
    rows = [
        DemandObservation(day=date(2026, 12, 7), resort=resort, zone="Anayet",
                          activity="rental", visitors=100)
        for resort in ("formigal", "panticosa")
    ]
    result = build_workforce_data_quality(rows)
    assert result["duplicate_key_count"] == 0
    assert len(result["groups"]) == 2
    assert {group["resort"] for group in result["groups"]} == {"formigal", "panticosa"}


def _workforce_client():
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def test_input_models_reject_extra_fields_booleans_and_blank_labels():
    row = _payload().history[0].model_dump()
    with pytest.raises(ValidationError):
        DemandObservation.model_validate({**row, "unexpected": "field"})
    with pytest.raises(ValidationError):
        DemandObservation.model_validate({**row, "visitors": True})
    with pytest.raises(ValidationError):
        DemandObservation.model_validate({**row, "zone": "   "})


def test_plan_rejects_duplicate_period_keys():
    payload = _payload()
    payload.periods.append(payload.periods[0].model_copy())
    with pytest.raises(ValidationError, match="periods must be unique"):
        WorkforcePlanRequest.model_validate(payload.model_dump())


def test_csv_rejects_malformed_structure_and_oversized_inputs():
    malformed = (
        b"day,resort,zone,activity,visitors,open\n"
        b'"2026-12-01,formigal,Anayet,rental,120,true\n'
    )
    assert parse_demand_csv(malformed)["errors"][0]["code"] == "invalid_csv_structure"
    oversized = parse_demand_csv(b"x" * (5 * 1024 * 1024 + 1))
    assert oversized["errors"][0]["code"] == "file_too_large"


def test_csv_rejects_oversized_fields_without_partial_rows():
    raw = (
        "day,resort,zone,activity,visitors,open\n"
        + "2026-12-01,formigal," + ("x" * 65537) + ",rental,120,true\n"
    ).encode()
    result = parse_demand_csv(raw)
    assert result["status"] == "rejected"
    assert result["observations"] == []
    assert result["errors"][0]["code"] == "field_too_large"


def test_workforce_health_is_public_but_planning_requires_auth(monkeypatch):
    monkeypatch.delenv("WORKFORCE_API_KEYS_SHA256_JSON", raising=False)
    client = _workforce_client()
    assert client.get("/api/v1/operations/workforce/health").status_code == 200
    response = client.post(
        "/api/v1/operations/workforce/plan",
        json=_payload().model_dump(mode="json"),
    )
    assert response.status_code == 401


def test_authenticated_workforce_plan_is_bound_to_tenant(monkeypatch):
    token = "local-test-token"
    digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
    monkeypatch.setenv("WORKFORCE_API_KEYS_SHA256_JSON", json.dumps({digest: "test-tenant"}))
    response = _workforce_client().post(
        "/api/v1/operations/workforce/plan",
        headers={"Authorization": f"Bearer {token}"},
        json=_payload().model_dump(mode="json"),
    )
    assert response.status_code == 200
    assert response.json()["tenant_id"] == "test-tenant"
    assert response.json()["validated_forecast"] is False
