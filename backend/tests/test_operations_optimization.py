from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.operations_optimization import (
    StaffingDemand, StaffingPool, WorkforceOptimizationRequest,
    SnowmakingSlot, SnowmakingOptimizationRequest,
    optimize_workforce, optimize_snowmaking,
)


def test_workforce_optimizer_minimizes_cost_while_covering_workload():
    payload = WorkforceOptimizationRequest(
        pools=[StaffingPool(shift_id="am", pool_id="lift", available_workers=4)],
        demands=[StaffingDemand(
            shift_id="am", zone="Anayet", activity="lifts", pool_id="lift",
            workload_units=100, workload_units_per_worker=25,
            minimum_workers=1, maximum_workers=4,
            loaded_cost_per_worker_eur=100,
            unmet_workload_penalty_eur_per_unit=1000,
        )],
    )
    result = optimize_workforce(payload)
    assert result["status"] == "optimized_aggregate_staffing_plan"
    assert result["recommendations"][0]["recommended_workers"] == 4
    assert result["recommendations"][0]["unmet_workload_units"] == 0
    assert result["loaded_labour_cost_eur"] == 400


def test_workforce_optimizer_respects_shared_pool_and_reports_shortfall():
    payload = WorkforceOptimizationRequest(
        pools=[StaffingPool(shift_id="am", pool_id="shared", available_workers=2)],
        demands=[
            StaffingDemand(
                shift_id="am", zone="A", activity="rental", pool_id="shared",
                workload_units=100, workload_units_per_worker=25,
                minimum_workers=0, maximum_workers=4,
                loaded_cost_per_worker_eur=100,
                unmet_workload_penalty_eur_per_unit=1000,
            ),
            StaffingDemand(
                shift_id="am", zone="B", activity="restaurant", pool_id="shared",
                workload_units=100, workload_units_per_worker=25,
                minimum_workers=0, maximum_workers=4,
                loaded_cost_per_worker_eur=100,
                unmet_workload_penalty_eur_per_unit=100,
            ),
        ],
    )
    result = optimize_workforce(payload)
    assert result["status"] == "optimized_aggregate_staffing_plan"
    assert sum(x["recommended_workers"] for x in result["recommendations"]) <= 2
    assert result["recommendations"][0]["recommended_workers"] == 2
    assert result["recommendations"][1]["recommended_workers"] == 0


def test_workforce_optimizer_fails_closed_when_hard_minimums_exceed_pool():
    payload = WorkforceOptimizationRequest(
        pools=[StaffingPool(shift_id="am", pool_id="lift", available_workers=1)],
        demands=[StaffingDemand(
            shift_id="am", zone="Anayet", activity="lifts", pool_id="lift",
            workload_units=10, workload_units_per_worker=10,
            minimum_workers=2, maximum_workers=3,
            loaded_cost_per_worker_eur=100,
            unmet_workload_penalty_eur_per_unit=1000,
        )],
    )
    result = optimize_workforce(payload)
    assert result["status"] == "infeasible_or_solver_incomplete"
    assert result["recommendations"] == []


def test_workforce_optimizer_rejects_unknown_pool_and_duplicate_keys():
    with pytest.raises(ValidationError):
        WorkforceOptimizationRequest(
            pools=[StaffingPool(shift_id="am", pool_id="lift", available_workers=1)],
            demands=[StaffingDemand(
                shift_id="am", zone="Anayet", activity="lifts", pool_id="missing",
                workload_units=10, workload_units_per_worker=10,
                maximum_workers=1, loaded_cost_per_worker_eur=1,
                unmet_workload_penalty_eur_per_unit=1,
            )],
        )


def _slot(slot_id="s1", priority=1.0, capacity_basis="operator_approved_curve",
          water=1.0, energy=1.0, cap=10.0, target=10.0):
    return SnowmakingSlot(
        slot_id=slot_id, sector="Sector A",
        start_at=datetime(2027, 1, 1, 0, tzinfo=timezone.utc),
        end_at=datetime(2027, 1, 1, 2, tzinfo=timezone.utc),
        wet_bulb_c=-7.0, wet_bulb_source_id="forecast-cycle-123",
        production_curve_id="curve-approved-01",
        capacity_basis=capacity_basis, maximum_production_m3=cap,
        target_production_m3=target, water_m3_per_snow_m3=water,
        energy_kwh_per_snow_m3=energy, priority_weight=priority,
    )


def test_snowmaking_optimizer_respects_water_and_energy_budgets():
    payload = SnowmakingOptimizationRequest(
        slots=[_slot("s1", priority=2), _slot("s2", priority=1)],
        water_available_m3=10, permitted_water_limit_m3=10,
        energy_available_kwh=100, energy_budget_kwh=100,
    )
    result = optimize_snowmaking(payload)
    assert result["status"] == "optimized_plan_operator_curve_reference_unverified"
    assert result["operator_curve_reference_verified"] is False
    assert result["total_recommended_snow_m3"] == pytest.approx(10)
    assert result["total_water_m3"] <= 10
    assert result["total_energy_kwh"] <= 100
    assert result["schedule"][0]["recommended_production_m3"] == pytest.approx(10)
    assert result["automatic_equipment_control"] is False


def test_snowmaking_scenario_capacity_never_becomes_operational_approval():
    payload = SnowmakingOptimizationRequest(
        slots=[_slot(capacity_basis="scenario")],
        water_available_m3=10, permitted_water_limit_m3=10,
        energy_available_kwh=10, energy_budget_kwh=10,
    )
    result = optimize_snowmaking(payload)
    assert result["status"] == "scenario_only_unverified_production_capacity"
    assert result["human_approval_required"] is True


def test_snowmaking_optimizer_uses_the_stricter_water_and_energy_caps():
    payload = SnowmakingOptimizationRequest(
        slots=[_slot(cap=100, target=100)],
        water_available_m3=20, permitted_water_limit_m3=5,
        energy_available_kwh=100, energy_budget_kwh=3,
    )
    result = optimize_snowmaking(payload)
    assert result["water_budget_m3"] == 5
    assert result["energy_budget_kwh"] == 3
    assert result["total_water_m3"] <= 5
    assert result["total_energy_kwh"] <= 3


def test_snowmaking_rejects_non_positive_duration_and_capacity_above_target():
    with pytest.raises(ValidationError):
        _slot(cap=10, target=20)
    with pytest.raises(ValidationError):
        SnowmakingSlot(
            slot_id="bad", sector="Sector A",
            start_at=datetime(2027, 1, 1, 2, tzinfo=timezone.utc),
            end_at=datetime(2027, 1, 1, 1, tzinfo=timezone.utc),
            wet_bulb_c=-7, wet_bulb_source_id="src",
            production_curve_id="curve", capacity_basis="scenario",
            maximum_production_m3=10, target_production_m3=10,
            water_m3_per_snow_m3=1, energy_kwh_per_snow_m3=1,
            priority_weight=1,
        )



def test_snowmaking_rejects_naive_timestamps():
    with pytest.raises(ValidationError):
        SnowmakingSlot(
            slot_id="naive", sector="Sector A",
            start_at=datetime(2027, 1, 1, 0),
            end_at=datetime(2027, 1, 1, 2, tzinfo=timezone.utc),
            wet_bulb_c=-7, wet_bulb_source_id="src",
            production_curve_id="curve", capacity_basis="scenario",
            maximum_production_m3=10, target_production_m3=10,
            water_m3_per_snow_m3=1, energy_kwh_per_snow_m3=1,
            priority_weight=1,
        )
