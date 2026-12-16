"""Offline, temporal holdout evaluation for NieveOps optimization plans.

This module evaluates frozen plans against subsequently recorded outcomes.
It does not train models, infer savings, or execute operational actions.
"""
from datetime import datetime
from hashlib import sha256
import json
from math import isclose
from pydantic import BaseModel, Field, model_validator


def _aware(value: datetime, field: str) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field} must include an explicit UTC offset")


def _evaluation_fingerprint(payload: BaseModel, plan_key: tuple[str, ...]) -> str:
    """Hash canonicalized input records for reproducibility, not source authentication."""
    data = payload.model_dump(mode="json")
    data["plans"] = sorted(
        data["plans"], key=lambda row: tuple(row[field] for field in plan_key)
    )
    data["actuals"] = sorted(
        data["actuals"], key=lambda row: tuple(row[field] for field in plan_key)
    )
    canonical = json.dumps(
        data, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )
    return sha256(canonical.encode("utf-8")).hexdigest()


class WorkforcePlanRecord(BaseModel):
    shift_id: str = Field(min_length=1, max_length=80)
    zone: str = Field(min_length=1, max_length=80)
    activity: str = Field(min_length=1, max_length=80)
    recommended_workers: int = Field(ge=0, le=10000)
    planned_workload_units: float = Field(ge=0, le=1e9)
    workload_units_per_worker: float = Field(gt=0, le=1e9)
    planned_loaded_labour_cost_eur: float = Field(ge=0, le=1e9)
    event_start_at: datetime
    event_end_at: datetime
    plan_generated_at: datetime

    @model_validator(mode="after")
    def temporal_order(self):
        for name in ("event_start_at", "event_end_at", "plan_generated_at"):
            _aware(getattr(self, name), name)
        if self.event_end_at <= self.event_start_at:
            raise ValueError("event_end_at must be later than event_start_at")
        if self.plan_generated_at >= self.event_start_at:
            raise ValueError("plan must be generated before the evaluated shift starts")
        return self


class WorkforceActualRecord(BaseModel):
    shift_id: str = Field(min_length=1, max_length=80)
    zone: str = Field(min_length=1, max_length=80)
    activity: str = Field(min_length=1, max_length=80)
    actual_workload_units: float = Field(ge=0, le=1e9)
    actual_workers: int = Field(ge=0, le=10000)
    actual_served_workload_units: float = Field(ge=0, le=1e9)
    actual_unmet_workload_units: float = Field(ge=0, le=1e9)
    actual_loaded_labour_cost_eur: float = Field(ge=0, le=1e9)
    actual_recorded_at: datetime

    @model_validator(mode="after")
    def validate_actual(self):
        _aware(self.actual_recorded_at, "actual_recorded_at")
        if not isclose(
            self.actual_served_workload_units + self.actual_unmet_workload_units,
            self.actual_workload_units, rel_tol=1e-6, abs_tol=1e-4
        ):
            raise ValueError("served plus unmet workload must equal actual workload")
        return self


class WorkforceEvaluationRequest(BaseModel):
    evaluation_start: datetime
    plans: list[WorkforcePlanRecord] = Field(min_length=1, max_length=20000)
    actuals: list[WorkforceActualRecord] = Field(min_length=1, max_length=20000)

    @model_validator(mode="after")
    def validate_join_and_holdout(self):
        _aware(self.evaluation_start, "evaluation_start")
        plan_keys = [(x.shift_id, x.zone, x.activity) for x in self.plans]
        actual_keys = [(x.shift_id, x.zone, x.activity) for x in self.actuals]
        if len(plan_keys) != len(set(plan_keys)) or len(actual_keys) != len(set(actual_keys)):
            raise ValueError("plan and actual keys must be unique by shift, zone and activity")
        if set(plan_keys) != set(actual_keys):
            raise ValueError("plans and actuals must have exactly matching keys")
        actual_by_key = { (x.shift_id, x.zone, x.activity): x for x in self.actuals }
        for plan in self.plans:
            key = (plan.shift_id, plan.zone, plan.activity)
            actual = actual_by_key[key]
            if plan.event_start_at < self.evaluation_start:
                raise ValueError("all evaluated shifts must start within the temporal holdout")
            if actual.actual_recorded_at < plan.event_end_at:
                raise ValueError("actual outcome must be recorded after the evaluated shift ends")
        return self


def evaluate_workforce(payload: WorkforceEvaluationRequest) -> dict:
    rows = []
    actual_by_key = {(x.shift_id, x.zone, x.activity): x for x in payload.actuals}
    total_actual_workload = total_unmet = total_actual_cost = total_planned_cost = 0.0
    absolute_workload_error = signed_workload_error = absolute_staff_error = 0.0
    understaffed_rows = overstaffed_rows = 0
    total_planned_capacity = total_actual_headcount = 0
    for plan in payload.plans:
        key = (plan.shift_id, plan.zone, plan.activity)
        actual = actual_by_key[key]
        capacity = plan.recommended_workers * plan.workload_units_per_worker
        total_actual_workload += actual.actual_workload_units
        total_unmet += actual.actual_unmet_workload_units
        total_actual_cost += actual.actual_loaded_labour_cost_eur
        total_planned_cost += plan.planned_loaded_labour_cost_eur
        workload_error = plan.planned_workload_units - actual.actual_workload_units
        staff_error = plan.recommended_workers - actual.actual_workers
        absolute_workload_error += abs(workload_error)
        signed_workload_error += workload_error
        absolute_staff_error += abs(staff_error)
        understaffed_rows += int(plan.recommended_workers < actual.actual_workers)
        overstaffed_rows += int(plan.recommended_workers > actual.actual_workers)
        total_planned_capacity += capacity
        total_actual_headcount += actual.actual_workers
        rows.append({
            "shift_id": plan.shift_id, "zone": plan.zone, "activity": plan.activity,
            "planned_workers": plan.recommended_workers, "actual_workers": actual.actual_workers,
            "staff_count_absolute_error": abs(staff_error),
            "staffing_status": "understaffed_vs_actual" if staff_error < 0 else ("overstaffed_vs_actual" if staff_error > 0 else "headcount_match"),
            "planned_workload_units": plan.planned_workload_units,
            "actual_workload_units": actual.actual_workload_units,
            "workload_signed_error_units": round(workload_error, 4),
            "workload_absolute_error_units": round(abs(plan.planned_workload_units - actual.actual_workload_units), 4),
            "planned_capacity_units": round(capacity, 4),
            "actual_served_workload_units": actual.actual_served_workload_units,
            "actual_unmet_workload_units": actual.actual_unmet_workload_units,
            "planned_loaded_labour_cost_eur": plan.planned_loaded_labour_cost_eur,
            "actual_loaded_labour_cost_eur": actual.actual_loaded_labour_cost_eur,
            "planned_minus_actual_cost_eur": round(plan.planned_loaded_labour_cost_eur - actual.actual_loaded_labour_cost_eur, 2),
        })
    n = len(rows)
    return {
        "status": "offline_temporal_holdout_evaluation_completed",
        "domain": "workforce",
        "evaluation_fingerprint_sha256": _evaluation_fingerprint(
            payload, ("shift_id", "zone", "activity")
        ),
        "input_provenance_status": "caller_supplied_unverified",
        "evaluation_start": payload.evaluation_start.isoformat(),
        "evaluation_count": n,
        "metrics": {
            "workload_mae_units": round(absolute_workload_error / n, 4),
            "workload_bias_planned_minus_actual_units": round(signed_workload_error / n, 4),
            "staff_count_mae": round(absolute_staff_error / n, 4),
            "understaffed_row_fraction": round(understaffed_rows / n, 4),
            "overstaffed_row_fraction": round(overstaffed_rows / n, 4),
            "planned_capacity_units_total": round(total_planned_capacity, 4),
            "actual_headcount_total": total_actual_headcount,
            "actual_unmet_workload_fraction": (total_unmet / total_actual_workload) if total_actual_workload else None,
            "planned_loaded_labour_cost_eur": round(total_planned_cost, 2),
            "actual_loaded_labour_cost_eur": round(total_actual_cost, 2),
            "planned_minus_actual_cost_eur": round(total_planned_cost - total_actual_cost, 2),
        },
        "rows": rows,
        "interpretation": "Descriptive comparison only. Planned-minus-actual cost is a forecast error, not savings or a causal treatment effect.",
        "limitations": [
            "The supplied plan and outcome records are not source-authenticated by this evaluator.",
            "Only shifts starting on or after evaluation_start are scored; every plan must predate its shift and every outcome must be recorded after shift end.",
            "No counterfactual, labour-law compliance, service quality or causal savings estimate is produced.",
        ],
    }


class SnowmakingPlanRecord(BaseModel):
    slot_id: str = Field(min_length=1, max_length=80)
    sector: str = Field(min_length=1, max_length=80)
    planned_production_m3: float = Field(ge=0, le=1e9)
    planned_water_m3: float = Field(ge=0, le=1e12)
    planned_energy_kwh: float = Field(ge=0, le=1e12)
    event_start_at: datetime
    event_end_at: datetime
    plan_generated_at: datetime

    @model_validator(mode="after")
    def temporal_order(self):
        for name in ("event_start_at", "event_end_at", "plan_generated_at"):
            _aware(getattr(self, name), name)
        if self.event_end_at <= self.event_start_at:
            raise ValueError("event_end_at must be later than event_start_at")
        if self.plan_generated_at >= self.event_start_at:
            raise ValueError("plan must be generated before the evaluated slot starts")
        return self


class SnowmakingActualRecord(BaseModel):
    slot_id: str = Field(min_length=1, max_length=80)
    sector: str = Field(min_length=1, max_length=80)
    actual_production_m3: float = Field(ge=0, le=1e9)
    actual_water_m3: float = Field(ge=0, le=1e12)
    actual_energy_kwh: float = Field(ge=0, le=1e12)
    actual_recorded_at: datetime

    @model_validator(mode="after")
    def aware_recorded_at(self):
        _aware(self.actual_recorded_at, "actual_recorded_at")
        return self


class SnowmakingEvaluationRequest(BaseModel):
    evaluation_start: datetime
    plans: list[SnowmakingPlanRecord] = Field(min_length=1, max_length=20000)
    actuals: list[SnowmakingActualRecord] = Field(min_length=1, max_length=20000)

    @model_validator(mode="after")
    def validate_join_and_holdout(self):
        _aware(self.evaluation_start, "evaluation_start")
        plan_keys = [(x.slot_id, x.sector) for x in self.plans]
        actual_keys = [(x.slot_id, x.sector) for x in self.actuals]
        if len(plan_keys) != len(set(plan_keys)) or len(actual_keys) != len(set(actual_keys)):
            raise ValueError("plan and actual keys must be unique by slot_id and sector")
        if set(plan_keys) != set(actual_keys):
            raise ValueError("plans and actuals must have exactly matching keys")
        actual_by_key = {(x.slot_id, x.sector): x for x in self.actuals}
        for plan in self.plans:
            if plan.event_start_at < self.evaluation_start:
                raise ValueError("all evaluated slots must start within the temporal holdout")
            actual = actual_by_key[(plan.slot_id, plan.sector)]
            if actual.actual_recorded_at < plan.event_end_at:
                raise ValueError("actual outcome must be recorded after the evaluated slot ends")
        return self


def evaluate_snowmaking(payload: SnowmakingEvaluationRequest) -> dict:
    rows = []
    actual_by_key = {(x.slot_id, x.sector): x for x in payload.actuals}
    production_error = water_error = energy_error = 0.0
    production_bias = 0.0
    total_actual_production = total_actual_water = total_actual_energy = 0.0
    total_planned_production = total_planned_water = total_planned_energy = 0.0
    for plan in payload.plans:
        actual = actual_by_key[(plan.slot_id, plan.sector)]
        production_error += abs(plan.planned_production_m3 - actual.actual_production_m3)
        production_bias += plan.planned_production_m3 - actual.actual_production_m3
        water_error += abs(plan.planned_water_m3 - actual.actual_water_m3)
        energy_error += abs(plan.planned_energy_kwh - actual.actual_energy_kwh)
        total_actual_production += actual.actual_production_m3
        total_actual_water += actual.actual_water_m3
        total_actual_energy += actual.actual_energy_kwh
        total_planned_production += plan.planned_production_m3
        total_planned_water += plan.planned_water_m3
        total_planned_energy += plan.planned_energy_kwh
        rows.append({
            "slot_id": plan.slot_id, "sector": plan.sector,
            "planned_production_m3": plan.planned_production_m3,
            "actual_production_m3": actual.actual_production_m3,
            "production_absolute_error_m3": round(abs(plan.planned_production_m3 - actual.actual_production_m3), 4),
            "planned_water_m3": plan.planned_water_m3, "actual_water_m3": actual.actual_water_m3,
            "planned_energy_kwh": plan.planned_energy_kwh, "actual_energy_kwh": actual.actual_energy_kwh,
        })
    n = len(rows)
    return {
        "status": "offline_temporal_holdout_evaluation_completed",
        "domain": "snowmaking",
        "evaluation_fingerprint_sha256": _evaluation_fingerprint(
            payload, ("slot_id", "sector")
        ),
        "input_provenance_status": "caller_supplied_unverified",
        "evaluation_start": payload.evaluation_start.isoformat(),
        "evaluation_count": n,
        "metrics": {
            "production_mae_m3": round(production_error / n, 4),
            "production_bias_planned_minus_actual_m3_per_slot": round(production_bias / n, 4),
            "water_mae_m3": round(water_error / n, 4),
            "energy_mae_kwh": round(energy_error / n, 4),
            "planned_production_m3": round(total_planned_production, 4),
            "actual_production_m3": round(total_actual_production, 4),
            "production_bias_planned_minus_actual_m3": round(total_planned_production - total_actual_production, 4),
            "planned_water_m3": round(total_planned_water, 4),
            "actual_water_m3": round(total_actual_water, 4),
            "planned_energy_kwh": round(total_planned_energy, 4),
            "actual_energy_kwh": round(total_actual_energy, 4),
            "planned_water_intensity_m3_per_snow_m3": round(total_planned_water / total_planned_production, 6) if total_planned_production else None,
            "actual_water_intensity_m3_per_snow_m3": round(total_actual_water / total_actual_production, 6) if total_actual_production else None,
            "planned_energy_intensity_kwh_per_snow_m3": round(total_planned_energy / total_planned_production, 6) if total_planned_production else None,
            "actual_energy_intensity_kwh_per_snow_m3": round(total_actual_energy / total_actual_production, 6) if total_actual_production else None,
        },
        "rows": rows,
        "interpretation": "Descriptive plan-versus-metered-outcome comparison; no production efficiency or causal savings claim.",
        "limitations": [
            "The supplied plan and actual meter records are not source-authenticated by this evaluator.",
            "Only slots starting on or after evaluation_start are scored; plans must predate slots and actuals must be recorded after slot end.",
            "No machine-level attribution, water-permit compliance or energy-price optimization is inferred.",
        ],
    }
