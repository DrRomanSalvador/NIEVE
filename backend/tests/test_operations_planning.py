from datetime import date, timedelta

import pytest
from pydantic import ValidationError

from app.operations_planning import (
    DemandObservation, PlanningPeriod, StaffingStandard,
    WorkforcePlanRequest, build_workforce_plan,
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
    payload.staffing_standards = []
    # model schema rejects empty standards, so a valid but unrelated standard is supplied.
    payload.staffing_standards = [StaffingStandard(
        zone="Portalet", activity="restaurant",
        visitors_per_worker_per_shift=20, minimum_workers=1,
        shift_hours=8, loaded_hourly_cost_eur=20,
    )]
    result = build_workforce_plan(payload)
    assert result["periods"][0]["status"] == "missing_staffing_standard"
    assert result["periods"][0]["staffing_recommendation"] is None
