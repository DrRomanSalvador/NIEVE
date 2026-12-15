"""Stateless, evidence-labelled weekly demand-to-workforce planning API.

This is a transparent historical weekday baseline and scenario calculator, not a
trained Aramon demand model. It abstains when the matching history is insufficient.
"""
from collections import defaultdict
from datetime import date
from math import ceil, isfinite
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field, model_validator

router = APIRouter(prefix="/api/v1/operations", tags=["operations-planning"])
MIN_MATCHING_HISTORY = 3


class DemandObservation(BaseModel):
    day: date
    zone: str = Field(min_length=1, max_length=80)
    activity: str = Field(min_length=1, max_length=80)
    visitors: int = Field(ge=0)
    open: bool = True
    capacity: int | None = Field(default=None, ge=1)


class PlanningPeriod(BaseModel):
    day: date
    zone: str = Field(min_length=1, max_length=80)
    activity: str = Field(min_length=1, max_length=80)
    scenario_multiplier: float = Field(default=1.0, ge=0.5, le=1.5)


class StaffingStandard(BaseModel):
    zone: str = Field(min_length=1, max_length=80)
    activity: str = Field(min_length=1, max_length=80)
    visitors_per_worker_per_shift: float = Field(gt=0, le=100000)
    minimum_workers: int = Field(default=0, ge=0, le=10000)
    shift_hours: float = Field(gt=0, le=24)
    loaded_hourly_cost_eur: float = Field(ge=0, le=100000)


class WorkforcePlanRequest(BaseModel):
    history: list[DemandObservation] = Field(min_length=1, max_length=20000)
    periods: list[PlanningPeriod] = Field(min_length=1, max_length=500)
    staffing_standards: list[StaffingStandard] = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def unique_standards(self):
        keys = [(x.zone, x.activity) for x in self.staffing_standards]
        if len(keys) != len(set(keys)):
            raise ValueError("staffing_standards must be unique by zone and activity")
        return self


def _quantile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    position = (len(ordered) - 1) * q
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return ordered[lower] * (1.0 - fraction) + ordered[upper] * fraction


def _staff_count(visitors: float, standard: StaffingStandard) -> int:
    return max(standard.minimum_workers, ceil(visitors / standard.visitors_per_worker_per_shift))


def build_workforce_plan(payload: WorkforcePlanRequest) -> dict:
    history = defaultdict(list)
    for row in payload.history:
        # Closed days and observations at/near capacity are censored demand.
        if not row.open or (row.capacity is not None and row.visitors >= row.capacity * 0.98):
            continue
        history[(row.zone, row.activity, row.day.weekday())].append(float(row.visitors))

    standards = {(x.zone, x.activity): x for x in payload.staffing_standards}
    results = []
    total_p50_cost = 0.0
    total_p90_cost = 0.0

    for period in payload.periods:
        key = (period.zone, period.activity)
        standard = standards.get(key)
        if standard is None:
            results.append({
                "day": period.day.isoformat(), "zone": period.zone, "activity": period.activity,
                "status": "missing_staffing_standard", "staffing_recommendation": None,
                "reason": "No client-approved productivity and cost standard for this zone/activity.",
            })
            continue

        samples = history.get((period.zone, period.activity, period.day.weekday()), [])
        if len(samples) < MIN_MATCHING_HISTORY:
            results.append({
                "day": period.day.isoformat(), "zone": period.zone, "activity": period.activity,
                "status": "insufficient_matching_history", "matching_history_count": len(samples),
                "minimum_required": MIN_MATCHING_HISTORY, "staffing_recommendation": None,
                "reason": "At least three uncensored observations for the same weekday, zone and activity are required.",
            })
            continue

        multiplier = period.scenario_multiplier
        demand = {
            "p10": _quantile(samples, 0.10) * multiplier,
            "p50": _quantile(samples, 0.50) * multiplier,
            "p90": _quantile(samples, 0.90) * multiplier,
        }
        staff = {q: _staff_count(v, standard) for q, v in demand.items()}
        costs = {
            q: count * standard.shift_hours * standard.loaded_hourly_cost_eur
            for q, count in staff.items()
        }
        total_p50_cost += costs["p50"]
        total_p90_cost += costs["p90"]
        results.append({
            "day": period.day.isoformat(), "zone": period.zone, "activity": period.activity,
            "status": "scenario_baseline_available", "model": "historical_same_weekday_empirical_quantiles",
            "model_validated": False, "matching_history_count": len(samples),
            "demand_scenario_multiplier": multiplier,
            "scenario_multiplier_source": "client_supplied_assumption_not_weather_model",
            "expected_visitors": {q: round(v, 2) for q, v in demand.items()},
            "staffing_recommendation": staff,
            "loaded_shift_cost_eur": {q: round(v, 2) for q, v in costs.items()},
            "minimum_staffing_constraint": standard.minimum_workers,
            "staffing_standard": {
                "visitors_per_worker_per_shift": standard.visitors_per_worker_per_shift,
                "shift_hours": standard.shift_hours,
                "loaded_hourly_cost_eur": standard.loaded_hourly_cost_eur,
            },
            "uncertainty_note": "Empirical weekday quantiles; not a calibrated predictive interval.",
        })

    valid = [x for x in results if x["status"] == "scenario_baseline_available"]
    return {
        "status": "scenario_plan_available" if valid else "abstained",
        "product": "NieveOps workforce planning",
        "planning_method": "historical_same_weekday_baseline_plus_explicit_scenario_multiplier",
        "validated_forecast": False,
        "automatic_assignment": False,
        "total_periods": len(results),
        "periods_with_recommendations": len(valid),
        "periods": results,
        "aggregate_cost_eur": {
            "p50": round(total_p50_cost, 2),
            "p90": round(total_p90_cost, 2),
        },
        "limitations": [
            "This endpoint does not ingest live weather or snow forecasts.",
            "Scenario multipliers are explicit client assumptions, not learned weather effects.",
            "Recommendations require client-approved productivity, minimum staffing and loaded-cost inputs.",
            "The historical baseline is not a validated demand forecast and must be backtested before operational use.",
            "Human approval is required; no hiring, dismissal, roster assignment or snowmaking command is executed.",
        ],
    }


@router.get("/workforce/health")
def workforce_planning_health():
    return {
        "status": "available",
        "method": "historical_same_weekday_scenario_baseline",
        "validated_forecast": False,
        "automatic_assignment": False,
    }


@router.post("/workforce/plan")
def workforce_plan(payload: WorkforcePlanRequest):
    return build_workforce_plan(payload)
