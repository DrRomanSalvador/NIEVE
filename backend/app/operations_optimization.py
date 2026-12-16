"""Constrained NieveOps workforce and snowmaking optimizers.

These are decision-support solvers, not autonomous roster or snow-gun controls.
All operational standards, capacities, costs and resource limits are explicit inputs.
"""
from datetime import datetime
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field, model_validator
from scipy.optimize import Bounds, LinearConstraint, linprog, milp
import numpy as np

router = APIRouter(prefix="/api/v1/operations", tags=["operations-optimization"])


class StaffingPool(BaseModel):
    shift_id: str = Field(min_length=1, max_length=80)
    pool_id: str = Field(min_length=1, max_length=80)
    available_workers: int = Field(ge=0, le=10000)


class StaffingDemand(BaseModel):
    shift_id: str = Field(min_length=1, max_length=80)
    zone: str = Field(min_length=1, max_length=80)
    activity: str = Field(min_length=1, max_length=80)
    pool_id: str = Field(min_length=1, max_length=80)
    workload_units: float = Field(ge=0, le=1e9)
    workload_units_per_worker: float = Field(gt=0, le=1e9)
    minimum_workers: int = Field(default=0, ge=0, le=10000)
    maximum_workers: int = Field(ge=0, le=10000)
    loaded_cost_per_worker_eur: float = Field(ge=0, le=1e7)
    unmet_workload_penalty_eur_per_unit: float = Field(ge=0, le=1e7)


class WorkforceOptimizationRequest(BaseModel):
    pools: list[StaffingPool] = Field(min_length=1, max_length=500)
    demands: list[StaffingDemand] = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def validate_pool_and_demand_keys(self):
        pool_keys = [(p.shift_id, p.pool_id) for p in self.pools]
        demand_keys = [(d.shift_id, d.zone, d.activity) for d in self.demands]
        if len(pool_keys) != len(set(pool_keys)):
            raise ValueError("staffing pools must be unique by shift_id and pool_id")
        if len(demand_keys) != len(set(demand_keys)):
            raise ValueError("staffing demands must be unique by shift_id, zone and activity")
        known_pools = set(pool_keys)
        for demand in self.demands:
            if (demand.shift_id, demand.pool_id) not in known_pools:
                raise ValueError("every staffing demand must reference a declared shift/pool")
            if demand.minimum_workers > demand.maximum_workers:
                raise ValueError("minimum_workers cannot exceed maximum_workers")
        return self


def optimize_workforce(payload: WorkforceOptimizationRequest) -> dict:
    """Minimize loaded labour cost plus explicit unmet-workload penalties.

    Worker counts are integer variables. Shared pools prevent the same available
    workforce from being counted independently across activities. No person-level
    assignment or employment decision is produced.
    """
    pools = {(p.shift_id, p.pool_id): p.available_workers for p in payload.pools}
    demands = payload.demands
    count = len(demands)
    for demand in demands:
        available = pools[(demand.shift_id, demand.pool_id)]
        if demand.minimum_workers > min(demand.maximum_workers, available):
            return {
                "status": "infeasible_or_solver_incomplete",
                "solver_status": 2,
                "solver_message": "A hard minimum staffing requirement exceeds the declared available pool.",
                "recommendations": [],
                "objective_cost_eur": None,
                "human_approval_required": True,
            }
    # Variables are [integer worker counts..., continuous unmet workload...].
    objective = np.array(
        [d.loaded_cost_per_worker_eur for d in demands]
        + [d.unmet_workload_penalty_eur_per_unit for d in demands],
        dtype=float,
    )
    integrality = np.array([1] * count + [0] * count, dtype=int)
    lower = np.array([d.minimum_workers for d in demands] + [0.0] * count, dtype=float)
    upper = np.array(
        [min(d.maximum_workers, pools[(d.shift_id, d.pool_id)]) for d in demands]
        + [d.workload_units for d in demands],
        dtype=float,
    )

    rows, lower_constraints, upper_constraints = [], [], []
    for i, demand in enumerate(demands):
        row = np.zeros(2 * count)
        row[i] = demand.workload_units_per_worker
        row[count + i] = 1.0
        rows.append(row)
        lower_constraints.append(demand.workload_units)
        upper_constraints.append(np.inf)

    pool_groups = {}
    for i, demand in enumerate(demands):
        pool_groups.setdefault((demand.shift_id, demand.pool_id), []).append(i)
    for pool_key, indices in pool_groups.items():
        row = np.zeros(2 * count)
        for i in indices:
            row[i] = 1.0
        rows.append(row)
        lower_constraints.append(-np.inf)
        upper_constraints.append(float(pools[pool_key]))

    result = milp(
        c=objective,
        integrality=integrality,
        bounds=Bounds(lower, upper),
        constraints=LinearConstraint(
            np.vstack(rows),
            np.asarray(lower_constraints, dtype=float),
            np.asarray(upper_constraints, dtype=float),
        ),
        options={"time_limit": 10.0},
    )
    if result.status != 0 or result.x is None:
        return {
            "status": "infeasible_or_solver_incomplete",
            "solver_status": int(result.status),
            "solver_message": str(result.message),
            "recommendations": [],
            "objective_cost_eur": None,
            "human_approval_required": True,
        }

    recommendations = []
    total_workers = 0
    total_cost = 0.0
    total_unmet = 0.0
    for i, demand in enumerate(demands):
        workers = int(round(float(result.x[i])))
        unmet = max(0.0, float(result.x[count + i]))
        labour_cost = workers * demand.loaded_cost_per_worker_eur
        penalty = unmet * demand.unmet_workload_penalty_eur_per_unit
        total_workers += workers
        total_cost += labour_cost
        total_unmet += unmet
        recommendations.append({
            "shift_id": demand.shift_id,
            "zone": demand.zone,
            "activity": demand.activity,
            "pool_id": demand.pool_id,
            "recommended_workers": workers,
            "workload_units": demand.workload_units,
            "covered_workload_units": round(min(
                demand.workload_units, workers * demand.workload_units_per_worker
            ), 4),
            "unmet_workload_units": round(unmet, 4),
            "loaded_labour_cost_eur": round(labour_cost, 2),
            "unmet_workload_penalty_eur": round(penalty, 2),
            "status": "fully_covered" if unmet <= 1e-7 else "capacity_limited",
        })
    return {
        "status": "optimized_aggregate_staffing_plan",
        "solver": "scipy.optimize.milp_highs",
        "objective_cost_eur": round(float(result.fun), 2),
        "loaded_labour_cost_eur": round(total_cost, 2),
        "unmet_workload_penalty_eur": round(
            sum(x["unmet_workload_penalty_eur"] for x in recommendations), 2
        ),
        "total_workers": total_workers,
        "total_unmet_workload_units": round(total_unmet, 4),
        "recommendations": recommendations,
        "scope": "aggregate headcount by shift, zone and activity; no individual roster assignment",
        "human_approval_required": True,
        "limitations": [
            "The solver enforces only the supplied pool availability, minimums, maximums, productivity and cost inputs.",
            "Labour law, collective agreements, qualifications, rest periods and individual availability are not inferred; encode and validate them before operational use.",
            "Penalty values are client assumptions, not measured service-loss costs.",
            "No hiring, dismissal, call-out or roster change is executed.",
        ],
    }


class SnowmakingSlot(BaseModel):
    slot_id: str = Field(min_length=1, max_length=80)
    sector: str = Field(min_length=1, max_length=80)
    start_at: datetime
    end_at: datetime
    wet_bulb_c: float = Field(ge=-40, le=20)
    wet_bulb_source_id: str = Field(min_length=1, max_length=160)
    production_curve_id: str = Field(min_length=1, max_length=160)
    capacity_basis: Literal["operator_approved_curve", "scenario"]
    maximum_production_m3: float = Field(ge=0, le=1e9)
    target_production_m3: float = Field(ge=0, le=1e9)
    water_m3_per_snow_m3: float = Field(gt=0, le=1e6)
    energy_kwh_per_snow_m3: float = Field(gt=0, le=1e6)
    priority_weight: float = Field(gt=0, le=1e6)

    @model_validator(mode="after")
    def validate_slot(self):
        if self.start_at.tzinfo is None or self.start_at.utcoffset() is None:
            raise ValueError("start_at must include an explicit UTC offset")
        if self.end_at.tzinfo is None or self.end_at.utcoffset() is None:
            raise ValueError("end_at must include an explicit UTC offset")
        if self.end_at <= self.start_at:
            raise ValueError("end_at must be later than start_at")
        if self.target_production_m3 > self.maximum_production_m3:
            raise ValueError("target production cannot exceed the declared slot capacity")
        return self


class SnowmakingOptimizationRequest(BaseModel):
    slots: list[SnowmakingSlot] = Field(min_length=1, max_length=500)
    water_available_m3: float = Field(ge=0, le=1e12)
    permitted_water_limit_m3: float = Field(ge=0, le=1e12)
    energy_available_kwh: float = Field(ge=0, le=1e12)
    energy_budget_kwh: float = Field(ge=0, le=1e12)

    @model_validator(mode="after")
    def validate_unique_slots(self):
        ids = [slot.slot_id for slot in self.slots]
        if len(ids) != len(set(ids)):
            raise ValueError("snowmaking slot_id values must be unique")
        return self


def optimize_snowmaking(payload: SnowmakingOptimizationRequest) -> dict:
    """Maximize client-weighted target snow volume under water and energy budgets.

    Slot capacities must come from an operator-approved production curve for an
    operational recommendation. Scenario capacities remain explicitly scenarios.
    """
    slots = payload.slots
    water_budget = min(payload.water_available_m3, payload.permitted_water_limit_m3)
    energy_budget = min(payload.energy_available_kwh, payload.energy_budget_kwh)
    objective = -np.asarray([slot.priority_weight for slot in slots], dtype=float)
    resource_matrix = np.asarray([
        [slot.water_m3_per_snow_m3 for slot in slots],
        [slot.energy_kwh_per_snow_m3 for slot in slots],
    ], dtype=float)
    result = linprog(
        c=objective,
        A_ub=resource_matrix,
        b_ub=np.asarray([water_budget, energy_budget], dtype=float),
        bounds=[
            (0.0, min(slot.maximum_production_m3, slot.target_production_m3))
            for slot in slots
        ],
        method="highs",
    )
    if not result.success or result.x is None:
        return {
            "status": "optimization_failed",
            "solver_status": int(result.status),
            "solver_message": str(result.message),
            "schedule": [],
            "human_approval_required": True,
        }

    schedule = []
    total_snow = total_water = total_energy = 0.0
    for slot, volume in zip(slots, result.x):
        volume = max(0.0, float(volume))
        water = volume * slot.water_m3_per_snow_m3
        energy = volume * slot.energy_kwh_per_snow_m3
        total_snow += volume
        total_water += water
        total_energy += energy
        schedule.append({
            "slot_id": slot.slot_id,
            "sector": slot.sector,
            "start_at": slot.start_at.isoformat(),
            "end_at": slot.end_at.isoformat(),
            "wet_bulb_c": slot.wet_bulb_c,
            "wet_bulb_source_id": slot.wet_bulb_source_id,
            "production_curve_id": slot.production_curve_id,
            "capacity_basis": slot.capacity_basis,
            "recommended_production_m3": round(volume, 4),
            "water_consumption_m3": round(water, 4),
            "energy_consumption_kwh": round(energy, 4),
            "target_production_m3": slot.target_production_m3,
            "target_completion_fraction": round(
                volume / slot.target_production_m3, 4
            ) if slot.target_production_m3 else None,
            "priority_weight": slot.priority_weight,
        })
    all_operator_curve_references_declared = all(
        slot.capacity_basis == "operator_approved_curve" for slot in slots
    )
    return {
        "status": (
            "optimized_plan_operator_curve_reference_unverified"
            if all_operator_curve_references_declared
            else "scenario_only_unverified_production_capacity"
        ),
        "solver": "scipy.optimize.linprog_highs",
        "objective_weighted_snow_volume": round(float(-result.fun), 4),
        "total_recommended_snow_m3": round(total_snow, 4),
        "total_water_m3": round(total_water, 4),
        "water_budget_m3": water_budget,
        "total_energy_kwh": round(total_energy, 4),
        "energy_budget_kwh": energy_budget,
        "schedule": schedule,
        "human_approval_required": True,
        "automatic_equipment_control": False,
        "operator_curve_reference_verified": False,
        "limitations": [
            "The operator_approved_curve value is a caller-declared basis label, not a cryptographically or externally verified approval.",
            "Production capacity is accepted as an explicit slot input; the API does not derive snow output from wet-bulb temperature.",
            "Water and energy constraints are only as complete as the supplied availability and permit limits.",
            "Environmental, hydraulic, electrical, maintenance and piste-priority constraints must be represented in the supplied slots and budgets.",
            "A scenario capacity never produces an operationally approved plan.",
        ],
    }


@router.post("/workforce/optimize")
def workforce_optimize(payload: WorkforceOptimizationRequest):
    return optimize_workforce(payload)


@router.post("/snowmaking/optimize")
def snowmaking_optimize(payload: SnowmakingOptimizationRequest):
    return optimize_snowmaking(payload)


@router.get("/optimization/health")
def optimization_health():
    return {
        "status": "available",
        "workforce_solver": "scipy.optimize.milp_highs",
        "snowmaking_solver": "scipy.optimize.linprog_highs",
        "validated_against_operational_outcomes": False,
        "automatic_actions": False,
    }
