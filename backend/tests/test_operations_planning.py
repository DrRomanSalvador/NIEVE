from datetime import date, timedelta

import pytest
from pydantic import ValidationError

from app.operations_planning import (
    DemandObservation, PlanningPeriod, StaffingStandard,
    WorkforcePlanRequest, build_workforce_plan,
    build_workforce_data_quality, build_rolling_backtest,
)


def _payload():
    target = date(2027, 1, 4)  # Monday
    history = [
        DemandObservation(day=target - timedelta(days=7 * n), zone="Anayet",
                          activity="rental", visitors=value)
        for n, value in enumerate([100, 120, 140], start=1)
    ]
    return WorkforcePlanRequest(
        history=history,
        periods=[PlanningPeriod(day=target, zone="Anayet", activity="rental")],
        staffing_standards=[StaffingStandard(
            zone="Anayet", activity="rental",
            visitors_per_worker_per_shift=25, minimum_workers=2,
            shift_hours=8, loaded_hourly_cost_eur=18,
        )],
    )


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
        DemandObservation(day=target - timedelta(days=28), zone="Anayet",
                          activity="rental", visitors=500, capacity=500),
        DemandObservation(day=target - timedelta(days=35), zone="Anayet",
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
        PlanningPeriod(day=date(2027, 1, 4), zone="Anayet",
                       activity="rental", scenario_multiplier=2.0)


def test_missing_staffing_standard_does_not_invent_staffing():
    payload = _payload()
    payload.staffing_standards = [StaffingStandard(
        zone="Portalet", activity="restaurant",
        visitors_per_worker_per_shift=20, minimum_workers=1,
        shift_hours=8, loaded_hourly_cost_eur=20,
    )]
    result = build_workforce_plan(payload)
    assert result["periods"][0]["status"] == "missing_staffing_standard"
    assert result["periods"][0]["staffing_recommendation"] is None


def test_data_quality_reports_duplicates_and_censored_rows_without_deduping():
    rows = [
        DemandObservation(day=date(2026, 12, 7), zone="Anayet", activity="rental", visitors=100),
        DemandObservation(day=date(2026, 12, 7), zone="Anayet", activity="rental", visitors=105),
        DemandObservation(day=date(2026, 12, 14), zone="Anayet", activity="rental",
                          visitors=500, capacity=500),
        DemandObservation(day=date(2026, 12, 21), zone="Anayet", activity="rental",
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
        DemandObservation(day=day, zone="Anayet", activity="rental", visitors=value)
        for day, value in zip(mondays, [100, 120, 140, 160, 180])
    ]
    result = build_rolling_backtest(rows)
    assert result["status"] == "backtest_completed_descriptive_only"
    assert result["prediction_count"] == 2
    assert result["skipped_insufficient_history"] == 3
    assert result["predictions"][0]["day"] == mondays[3].isoformat()
    assert result["predictions"][0]["training_rows"] == 3
    assert result["predictions"][1]["training_rows"] == 4
    assert result["predictions"][1]["p50"] == 130
    assert result["metrics"]["mae_visitors"] >= 0
    assert "not evidence" in result["interpretation"]


def test_rolling_backtest_never_uses_same_day_or_future_observations():
    target = date(2027, 1, 4)
    rows = [
        DemandObservation(day=target - timedelta(days=21), zone="Anayet",
                          activity="rental", visitors=100),
        DemandObservation(day=target - timedelta(days=14), zone="Anayet",
                          activity="rental", visitors=100),
        DemandObservation(day=target - timedelta(days=7), zone="Anayet",
                          activity="rental", visitors=100),
        DemandObservation(day=target, zone="Anayet", activity="rental", visitors=200),
        DemandObservation(day=target + timedelta(days=7), zone="Anayet",
                          activity="rental", visitors=10000),
    ]
    result = build_rolling_backtest(rows)
    target_prediction = next(p for p in result["predictions"] if p["day"] == target.isoformat())
    assert target_prediction["p50"] == 100
    assert target_prediction["training_rows"] == 3



def test_rolling_backtest_abstains_when_observation_keys_are_duplicated():
    day = date(2026, 12, 7)
    rows = [
        DemandObservation(day=day, zone="Anayet", activity="rental", visitors=100),
        DemandObservation(day=day, zone="Anayet", activity="rental", visitors=1000),
    ]
    result = build_rolling_backtest(rows)
    assert result["status"] == "review_required_duplicate_observations"
    assert result["duplicate_key_count"] == 1
    assert result["prediction_count"] == 0
    assert result["metrics"] is None



def test_rolling_backtest_excludes_censored_rows_from_future_quantiles():
    mondays = [date(2026, 12, 7) + timedelta(days=7 * i) for i in range(5)]
    rows = [
        DemandObservation(day=mondays[0], zone="Anayet", activity="rental", visitors=100),
        DemandObservation(day=mondays[1], zone="Anayet", activity="rental", visitors=120),
        DemandObservation(day=mondays[2], zone="Anayet", activity="rental", visitors=140),
        DemandObservation(day=mondays[3], zone="Anayet", activity="rental", visitors=500, capacity=500),
        DemandObservation(day=mondays[4], zone="Anayet", activity="rental", visitors=200),
    ]
    result = build_rolling_backtest(rows)
    target = next(p for p in result["predictions"] if p["day"] == mondays[4].isoformat())
    assert result["skipped_censored_targets"] == 1
    assert target["training_rows"] == 3
    assert target["p50"] == 120



def test_workforce_plan_rejects_duplicate_historical_observation_keys():
    payload = _payload()
    with pytest.raises(ValidationError, match="duplicate day/zone/activity"):
        WorkforcePlanRequest(
            history=payload.history + [payload.history[0].model_copy()],
            periods=payload.periods,
            staffing_standards=payload.staffing_standards,
        )
