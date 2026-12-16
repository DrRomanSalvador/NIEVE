from datetime import datetime, timezone, timedelta

import pytest
from pydantic import ValidationError

from app.operations_evaluation import (
    WorkforceEvaluationRequest, WorkforcePlanRecord, WorkforceActualRecord,
    SnowmakingEvaluationRequest, SnowmakingPlanRecord, SnowmakingActualRecord,
    evaluate_workforce, evaluate_snowmaking,
)

UTC = timezone.utc
EVAL = datetime(2027, 1, 1, tzinfo=UTC)


def test_workforce_evaluation_joins_frozen_plan_to_later_actuals():
    start, end = EVAL + timedelta(days=1), EVAL + timedelta(days=1, hours=8)
    payload = WorkforceEvaluationRequest(
        evaluation_start=EVAL,
        plans=[WorkforcePlanRecord(
            shift_id="am", zone="Anayet", activity="lifts", recommended_workers=4,
            planned_workload_units=100, workload_units_per_worker=25,
            planned_loaded_labour_cost_eur=400, plan_generated_at=EVAL,
            event_start_at=start, event_end_at=end,
        )],
        actuals=[WorkforceActualRecord(
            shift_id="am", zone="Anayet", activity="lifts",
            actual_workload_units=120, actual_workers=5,
            actual_served_workload_units=110, actual_unmet_workload_units=10,
            actual_loaded_labour_cost_eur=525, actual_recorded_at=end + timedelta(minutes=5),
        )],
    )
    result = evaluate_workforce(payload)
    assert result["status"] == "offline_temporal_holdout_evaluation_completed"
    assert len(result["evaluation_fingerprint_sha256"]) == 64
    assert result["input_provenance_status"] == "caller_supplied_unverified"
    changed = payload.model_copy(update={
        "actuals": [payload.actuals[0].model_copy(update={
            "actual_workload_units": 121, "actual_served_workload_units": 111
        })]
    })
    assert evaluate_workforce(changed)["evaluation_fingerprint_sha256"] != result["evaluation_fingerprint_sha256"]
    assert result["metrics"]["workload_mae_units"] == 20
    assert result["metrics"]["staff_count_mae"] == 1
    assert result["metrics"]["workload_bias_planned_minus_actual_units"] == -20
    assert result["metrics"]["understaffed_row_fraction"] == 1
    assert result["metrics"]["overstaffed_row_fraction"] == 0
    assert result["rows"][0]["staffing_status"] == "understaffed_vs_actual"
    assert result["metrics"]["actual_unmet_workload_fraction"] == pytest.approx(10 / 120)
    assert result["metrics"]["planned_minus_actual_cost_eur"] == -125
    assert "not savings" in result["interpretation"]


def test_workforce_evaluation_rejects_plan_created_after_shift_start():
    start, end = EVAL + timedelta(days=1), EVAL + timedelta(days=1, hours=8)
    with pytest.raises(ValidationError):
        WorkforcePlanRecord(
            shift_id="am", zone="A", activity="lifts", recommended_workers=1,
            planned_workload_units=10, workload_units_per_worker=10,
            planned_loaded_labour_cost_eur=100, plan_generated_at=start,
            event_start_at=start, event_end_at=end,
        )


def test_workforce_evaluation_rejects_actual_recorded_before_shift_end():
    start, end = EVAL + timedelta(days=1), EVAL + timedelta(days=1, hours=8)
    with pytest.raises(ValidationError):
        WorkforceEvaluationRequest(
            evaluation_start=EVAL,
            plans=[WorkforcePlanRecord(
                shift_id="am", zone="A", activity="lifts", recommended_workers=1,
                planned_workload_units=10, workload_units_per_worker=10,
                planned_loaded_labour_cost_eur=100, plan_generated_at=EVAL,
                event_start_at=start, event_end_at=end,
            )],
            actuals=[WorkforceActualRecord(
                shift_id="am", zone="A", activity="lifts", actual_workload_units=10,
                actual_workers=1, actual_served_workload_units=10,
                actual_unmet_workload_units=0, actual_loaded_labour_cost_eur=100,
                actual_recorded_at=end - timedelta(seconds=1),
            )],
        )


def test_workforce_evaluation_requires_exact_plan_actual_join_and_balanced_workload():
    with pytest.raises(ValidationError):
        WorkforceActualRecord(
            shift_id="am", zone="A", activity="lifts", actual_workload_units=10,
            actual_workers=1, actual_served_workload_units=9,
            actual_unmet_workload_units=0, actual_loaded_labour_cost_eur=100,
            actual_recorded_at=EVAL + timedelta(days=2),
        )


def test_snowmaking_evaluation_computes_metered_plan_errors():
    start, end = EVAL + timedelta(days=1), EVAL + timedelta(days=1, hours=2)
    payload = SnowmakingEvaluationRequest(
        evaluation_start=EVAL,
        plans=[SnowmakingPlanRecord(
            slot_id="s1", sector="Anayet", planned_production_m3=100,
            planned_water_m3=75, planned_energy_kwh=120,
            plan_generated_at=EVAL, event_start_at=start, event_end_at=end,
        )],
        actuals=[SnowmakingActualRecord(
            slot_id="s1", sector="Anayet", actual_production_m3=90,
            actual_water_m3=70, actual_energy_kwh=110,
            actual_recorded_at=end + timedelta(minutes=1),
        )],
    )
    result = evaluate_snowmaking(payload)
    assert len(result["evaluation_fingerprint_sha256"]) == 64
    assert result["input_provenance_status"] == "caller_supplied_unverified"
    assert result["metrics"]["production_mae_m3"] == 10
    assert result["metrics"]["water_mae_m3"] == 5
    assert result["metrics"]["energy_mae_kwh"] == 10
    assert result["metrics"]["production_bias_planned_minus_actual_m3"] == 10
    assert result["metrics"]["production_bias_planned_minus_actual_m3_per_slot"] == 10
    assert result["metrics"]["planned_water_intensity_m3_per_snow_m3"] == pytest.approx(0.75)
    assert result["metrics"]["actual_water_intensity_m3_per_snow_m3"] == pytest.approx(70 / 90)
    assert result["metrics"]["planned_energy_intensity_kwh_per_snow_m3"] == pytest.approx(1.2)
    assert result["metrics"]["actual_energy_intensity_kwh_per_snow_m3"] == pytest.approx(110 / 90)


def test_snowmaking_evaluation_rejects_temporal_leakage_and_key_mismatch():
    start, end = EVAL + timedelta(days=1), EVAL + timedelta(days=1, hours=2)
    plan = SnowmakingPlanRecord(
        slot_id="s1", sector="A", planned_production_m3=10,
        planned_water_m3=8, planned_energy_kwh=12,
        plan_generated_at=EVAL, event_start_at=start, event_end_at=end,
    )
    actual = SnowmakingActualRecord(
        slot_id="other", sector="A", actual_production_m3=10,
        actual_water_m3=8, actual_energy_kwh=12, actual_recorded_at=end + timedelta(minutes=1),
    )
    with pytest.raises(ValidationError):
        SnowmakingEvaluationRequest(evaluation_start=EVAL, plans=[plan], actuals=[actual])
    with pytest.raises(ValidationError):
        SnowmakingPlanRecord(
            slot_id="s2", sector="A", planned_production_m3=10,
            planned_water_m3=8, planned_energy_kwh=12,
            plan_generated_at=start, event_start_at=start, event_end_at=end,
        )



def test_workforce_evaluation_returns_null_unmet_fraction_for_zero_workload():
    start, end = EVAL + timedelta(days=1), EVAL + timedelta(days=1, hours=8)
    payload = WorkforceEvaluationRequest(
        evaluation_start=EVAL,
        plans=[WorkforcePlanRecord(
            shift_id="idle", zone="A", activity="lifts", recommended_workers=0,
            planned_workload_units=0, workload_units_per_worker=1,
            planned_loaded_labour_cost_eur=0, plan_generated_at=EVAL,
            event_start_at=start, event_end_at=end,
        )],
        actuals=[WorkforceActualRecord(
            shift_id="idle", zone="A", activity="lifts", actual_workload_units=0,
            actual_workers=0, actual_served_workload_units=0,
            actual_unmet_workload_units=0, actual_loaded_labour_cost_eur=0,
            actual_recorded_at=end + timedelta(minutes=1),
        )],
    )
    assert evaluate_workforce(payload)["metrics"]["actual_unmet_workload_fraction"] is None


def test_snowmaking_evaluation_returns_null_intensity_when_production_is_zero():
    start, end = EVAL + timedelta(days=1), EVAL + timedelta(days=1, hours=2)
    payload = SnowmakingEvaluationRequest(
        evaluation_start=EVAL,
        plans=[SnowmakingPlanRecord(
            slot_id="idle", sector="A", planned_production_m3=0,
            planned_water_m3=0, planned_energy_kwh=0,
            plan_generated_at=EVAL, event_start_at=start, event_end_at=end,
        )],
        actuals=[SnowmakingActualRecord(
            slot_id="idle", sector="A", actual_production_m3=0,
            actual_water_m3=0, actual_energy_kwh=0,
            actual_recorded_at=end + timedelta(minutes=1),
        )],
    )
    metrics = evaluate_snowmaking(payload)["metrics"]
    assert metrics["planned_water_intensity_m3_per_snow_m3"] is None
    assert metrics["actual_water_intensity_m3_per_snow_m3"] is None
    assert metrics["planned_energy_intensity_kwh_per_snow_m3"] is None
    assert metrics["actual_energy_intensity_kwh_per_snow_m3"] is None
