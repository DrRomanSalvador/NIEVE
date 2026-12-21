from datetime import date, timedelta

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.operations_planning import (
    DemandObservation, PlanningPeriod, StaffingStandard,
    WorkforcePlanRequest, build_workforce_plan,
    build_workforce_data_quality, build_rolling_backtest, parse_demand_csv,
    require_operations_key, router as operations_router, load_iaest_tourism_context, load_weather_context, load_formigal_weather_snapshot,
)


def _payload():
    target = date(2027, 1, 4)  # Monday
    history = [
        DemandObservation(resort="formigal", day=target - timedelta(days=7 * n), zone="Anayet",
                          activity="rental", visitors=value, open=True)
        for n, value in enumerate([100, 120, 140], start=1)
    ]
    return WorkforcePlanRequest(
        history=history,
        periods=[PlanningPeriod(resort="formigal", day=target, zone="Anayet", activity="rental")],
        staffing_standards=[StaffingStandard(resort="formigal", 
            zone="Anayet", activity="rental",
            visitors_per_worker_per_shift=25, minimum_workers=2,
            shift_hours=8, loaded_hourly_cost_eur=18,
        )],
    )



def test_formigal_weather_endpoint_fetches_live_feed_and_marks_retrieval():
    import asyncio
    from datetime import datetime, timezone
    from unittest.mock import patch
    import app.operations_planning as module

    stamp = datetime.now(timezone.utc).isoformat()
    payload = {
        "generated_utc": stamp,
        "point": [42.7771, -0.3593, 1800],
        "cols": ["Tmin_C", "Tmax_C", "precip_mm", "lluvia_mm", "nieve_cm",
                 "viento_max_kmh", "racha_max_kmh", "viento_dir_grados",
                 "isocero_min_m", "isocero_max_m"],
        "models": {"GFS": {
            "retrieved_utc": stamp,
            "days": {"2026-12-21": [-4, -1, 2, 0, 1, 10, 20, 180, 900, 1500]},
        }},
    }

    class Response:
        def raise_for_status(self):
            return None
        def json(self):
            return payload

    class Client:
        def __init__(self, *args, **kwargs):
            pass
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return False
        async def get(self, *args, **kwargs):
            return Response()

    with patch.object(module.httpx, "AsyncClient", Client):
        result = asyncio.run(module.load_formigal_weather_snapshot())
    assert result["_ingestion"]["status"] == "LIVE_FEED"
    assert result["_ingestion"]["freshness"] == "FRESH"
    assert result["_ingestion"]["automated_refresh"] is False
    assert result["_ingestion"]["commercial_use_status"] == "UNVERIFIED"
    assert result["generated_utc"] == stamp


def test_formigal_weather_endpoint_rejects_stale_model_even_when_edition_is_fresh():
    import asyncio
    from datetime import datetime, timedelta, timezone
    from unittest.mock import patch
    import app.operations_planning as module

    now = datetime.now(timezone.utc)
    payload = {
        "generated_utc": now.isoformat(),
        "point": [42.7771, -0.3593, 1800],
        "cols": ["Tmin_C", "Tmax_C", "precip_mm", "lluvia_mm", "nieve_cm",
                 "viento_max_kmh", "racha_max_kmh", "viento_dir_grados",
                 "isocero_min_m", "isocero_max_m"],
        "models": {"GFS": {
            "retrieved_utc": (now - timedelta(hours=7)).isoformat(),
            "days": {"2026-12-21": [-4, -1, 2, 0, 1, 10, 20, 180, 900, 1500]},
        }},
    }

    class Response:
        def raise_for_status(self):
            return None
        def json(self):
            return payload

    class Client:
        def __init__(self, *args, **kwargs):
            pass
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return False
        async def get(self, *args, **kwargs):
            return Response()

    with patch.object(module.httpx, "AsyncClient", Client):
        with pytest.raises(HTTPException) as error:
            asyncio.run(module.load_formigal_weather_snapshot())
    assert error.value.status_code == 503



def test_formigal_weather_endpoint_rejects_a_different_geographic_point():
    import asyncio
    from datetime import datetime, timezone
    from unittest.mock import patch
    import app.operations_planning as module

    stamp = datetime.now(timezone.utc).isoformat()
    payload = {
        "generated_utc": stamp,
        "point": [42.72, -0.28, 1800],
        "cols": module.FORMIGAL_WEATHER_COLS,
        "models": {"GFS": {
            "retrieved_utc": stamp,
            "days": {"2026-12-21": [-4, -1, 2, 0, 1, 10, 20, 180, 900, 1500]},
        }},
    }

    class Response:
        def raise_for_status(self):
            return None
        def json(self):
            return payload

    class Client:
        def __init__(self, *args, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): return False
        async def get(self, *args, **kwargs): return Response()

    with patch.object(module.httpx, "AsyncClient", Client):
        with pytest.raises(HTTPException) as error:
            asyncio.run(module.load_formigal_weather_snapshot())
    assert error.value.status_code == 503


def test_formigal_weather_endpoint_rejects_physically_implausible_values():
    import asyncio
    from datetime import datetime, timezone
    from unittest.mock import patch
    import app.operations_planning as module

    stamp = datetime.now(timezone.utc).isoformat()
    payload = {
        "generated_utc": stamp,
        "point": [42.7771, -0.3593, 1800],
        "cols": module.FORMIGAL_WEATHER_COLS,
        "models": {"GFS": {
            "retrieved_utc": stamp,
            "days": {"2026-12-21": [-4, -1, 2, 0, 1, 10, 9999, 180, 900, 1500]},
        }},
    }

    class Response:
        def raise_for_status(self):
            return None
        def json(self):
            return payload

    class Client:
        def __init__(self, *args, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): return False
        async def get(self, *args, **kwargs): return Response()

    with patch.object(module.httpx, "AsyncClient", Client):
        with pytest.raises(HTTPException) as error:
            asyncio.run(module.load_formigal_weather_snapshot())
    assert error.value.status_code == 503

def test_nevasport_forecast_is_reference_only_and_formigal_weather_unverified():
    context = load_weather_context()
    assert context["status"] == "REFERENCE_ONLY"
    assert context["source"]["valid_until"] == "2026-12-23"
    assert context["source"]["forecast_skill_validation"] == "NOT_BACKTESTED"
    assert context["regional_forecast"]["snow_accumulation_cm"]["formigal"]["min"] == 100
    assert context["regional_forecast"]["snow_accumulation_cm"]["panticosa"]["approx"] == 100
    assert context["secondary_source"]["status"] == "UNVERIFIED"
    assert "not observed" in context["interpretation"]


def test_iaest_context_is_regional_and_never_promoted_to_resort_visits():
    context = load_iaest_tourism_context()
    assert context["source"]["geographic_scope"] == "Pirineo aragonés"
    assert context["source"]["reference_period"] == "2026-03"
    assert context["source"]["latest_available_reference_period"] == "2026-10"
    assert context["source"]["latest_available_data_status"] == "NOT_YET_IMPORTED"
    assert len(context["categories"]) == 4
    assert {row["type"]: (row["travelers"], row["overnights"]) for row in context["categories"]} == {
        "hoteles": (69140, 173622), "turismo_rural": (7420, 20254),
        "apartamentos_turisticos": (9795, 23688), "campings": (7611, 20733),
    }
    assert "Not Formigal/Panticosa skier visits" in context["interpretation"]
    assert context["source"]["license_status"] == "REUSE_PERMITTED_UNDER_LAW_37_2007_ATTRIBUTION_REQUIRED"
    assert context["source"]["reuse_authorization_required"] is False


def test_operations_api_key_fails_closed(monkeypatch):
    monkeypatch.delenv("NIEVE_OPERATIONS_API_KEY", raising=False)
    with pytest.raises(HTTPException) as missing:
        require_operations_key("anything")
    assert getattr(missing.value, "status_code", None) == 503

    monkeypatch.setenv("NIEVE_OPERATIONS_API_KEY", "short")
    with pytest.raises(HTTPException) as weak:
        require_operations_key("short")
    assert getattr(weak.value, "status_code", None) == 503

    strong_key = "x" * 48
    monkeypatch.setenv("NIEVE_OPERATIONS_API_KEY", strong_key)
    with pytest.raises(HTTPException) as invalid:
        require_operations_key("wrong-secret")
    assert getattr(invalid.value, "status_code", None) == 401
    assert require_operations_key(strong_key) is None


def test_every_workforce_route_has_the_authentication_dependency():
    assert operations_router.routes
    for route in operations_router.routes:
        assert any(
            dependency.call is require_operations_key
            for dependency in route.dependant.dependencies
        ), route.path



def test_workforce_numeric_inputs_have_safe_domain_bounds():
    with pytest.raises(ValidationError):
        DemandObservation(day=date(2026, 12, 7), resort="formigal",
                          zone="Anayet", activity="rental",
                          visitors=1_000_000_001, open=True)
    with pytest.raises(ValidationError):
        DemandObservation(day=date(2026, 12, 7), resort="formigal",
                          zone="Anayet", activity="rental",
                          visitors=100, capacity=1_000_000_001, open=True)
    with pytest.raises(ValidationError):
        StaffingStandard(resort="formigal", zone="Anayet", activity="rental",
                         visitors_per_worker_per_shift=0.0001, shift_hours=8,
                         loaded_hourly_cost_eur=18)


def test_observation_open_state_is_required_not_assumed():
    with pytest.raises(ValidationError):
        DemandObservation(day=date(2026, 12, 7), resort="formigal",
                          zone="Anayet", activity="rental", visitors=100)


def test_resort_is_a_strict_required_discriminator():
    with pytest.raises(ValidationError):
        DemandObservation(day=date(2026, 12, 7), resort="both",
                          zone="Anayet", activity="rental", visitors=100, open=True)
    with pytest.raises(ValidationError):
        PlanningPeriod(day=date(2026, 12, 7), resort="unknown",
                       zone="Anayet", activity="rental")
    with pytest.raises(ValidationError):
        StaffingStandard(resort="unknown", zone="Anayet", activity="rental",
                         visitors_per_worker_per_shift=25, shift_hours=8,
                         loaded_hourly_cost_eur=18)


def test_workforce_history_and_standards_are_isolated_by_resort():
    payload = _payload()
    target = payload.periods[0].day
    payload.history.extend([
        DemandObservation(day=target - timedelta(days=7 * n), resort="panticosa",
                          zone="Anayet", activity="rental", visitors=value, open=True)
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
    assert result["coverage_by_resort"]["formigal"]["periods_with_recommendations"] == 1
    assert result["coverage_by_resort"]["panticosa"]["periods_with_recommendations"] == 1
    assert result["sum_of_period_cost_quantiles_by_resort_eur"]["formigal"]["p50"] == 720
    assert result["sum_of_period_cost_quantiles_by_resort_eur"]["panticosa"]["p50"] == 3456
    assert result["aggregate_cost_eur"]["p50"] == 4176
    assert "not portfolio-level quantiles" in result["aggregate_cost_interpretation"]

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
        DemandObservation(resort="formigal", day=target - timedelta(days=28), zone="Anayet",
                          activity="rental", visitors=500, capacity=500, open=True),
        DemandObservation(resort="formigal", day=target - timedelta(days=35), zone="Anayet",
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
        PlanningPeriod(resort="formigal", day=date(2027, 1, 4), zone="Anayet",
                       activity="rental", scenario_multiplier=2.0)


def test_missing_staffing_standard_does_not_invent_staffing():
    payload = _payload()
    payload.staffing_standards = [StaffingStandard(resort="formigal", 
        zone="Portalet", activity="restaurant",
        visitors_per_worker_per_shift=20, minimum_workers=1,
        shift_hours=8, loaded_hourly_cost_eur=20,
    )]
    result = build_workforce_plan(payload)
    assert result["periods"][0]["status"] == "missing_staffing_standard"
    assert result["periods"][0]["staffing_recommendation"] is None


def test_data_quality_reports_duplicates_and_censored_rows_without_deduping():
    rows = [
        DemandObservation(resort="formigal", day=date(2026, 12, 7), zone="Anayet", activity="rental", visitors=100, open=True),
        DemandObservation(resort="formigal", day=date(2026, 12, 7), zone="Anayet", activity="rental", visitors=105, open=True),
        DemandObservation(resort="formigal", day=date(2026, 12, 14), zone="Anayet", activity="rental",
                          visitors=500, capacity=500, open=True),
        DemandObservation(resort="formigal", day=date(2026, 12, 21), zone="Anayet", activity="rental",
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
        DemandObservation(resort="formigal", day=day, zone="Anayet", activity="rental", visitors=value, open=True)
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


def test_rolling_backtest_never_uses_same_day_or_future_observations():
    target = date(2027, 1, 4)
    rows = [
        DemandObservation(resort="formigal", day=target - timedelta(days=21), zone="Anayet",
                          activity="rental", visitors=100, open=True),
        DemandObservation(resort="formigal", day=target - timedelta(days=14), zone="Anayet",
                          activity="rental", visitors=100, open=True),
        DemandObservation(resort="formigal", day=target - timedelta(days=7), zone="Anayet",
                          activity="rental", visitors=100, open=True),
        DemandObservation(resort="formigal", day=target, zone="Anayet", activity="rental", visitors=200, open=True),
        DemandObservation(resort="formigal", day=target + timedelta(days=7), zone="Anayet",
                          activity="rental", visitors=10000, open=True),
    ]
    result = build_rolling_backtest(rows)
    target_prediction = next(p for p in result["predictions"] if p["day"] == target.isoformat())
    assert target_prediction["p50"] == 100
    assert target_prediction["training_rows"] == 3




def test_identical_zone_activity_and_date_are_distinct_between_resorts():
    rows = [
        DemandObservation(day=date(2026, 12, 7), resort="formigal",
                          zone="Anayet", activity="rental", visitors=100, open=True),
        DemandObservation(day=date(2026, 12, 7), resort="panticosa",
                          zone="Anayet", activity="rental", visitors=200, open=True),
    ]
    quality = build_workforce_data_quality(rows)
    assert quality["duplicate_key_count"] == 0
    assert {group["resort"] for group in quality["groups"]} == {"formigal", "panticosa"}


def test_csv_requires_explicit_resort_column():
    raw = (
        "day,zone,activity,visitors,open\n"
        "2026-12-01,Anayet,rental,120,true\n"
    ).encode()
    result = parse_demand_csv(raw)
    assert result["status"] == "rejected"
    assert result["errors"][0]["code"] == "invalid_headers"
    assert "resort" in result["errors"][0]["missing"]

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
    raw = "day,zone,activity,visitors\n2026-12-01,Anayet,rental,120\n".encode()
    result = parse_demand_csv(raw)
    assert result["status"] == "rejected"
    assert result["errors"][0]["code"] == "invalid_headers"
    assert result["observations"] == []


def test_csv_preview_rejects_entire_file_on_any_invalid_row():
    raw = (
        "day,resort,zone,activity,visitors,open\n"
        "2026-12-01,formigal,Anayet,rental,120,true\n"
        "not-a-date,Anayet,rental,not-an-int,unknown\n"
    ).encode()
    result = parse_demand_csv(raw)
    assert result["status"] == "rejected"
    assert result["valid_rows_before_rejection"] == 1
    assert result["observations"] == []


def test_csv_preview_caps_error_report_at_100_entries():
    rows = ["day,resort,zone,activity,visitors,open"]
    rows.extend(["invalid-date,formigal,Anayet,rental,not-an-int,maybe"] * 120)
    result = parse_demand_csv("\n".join(rows).encode())
    assert result["status"] == "rejected"
    assert result["error_count"] == 100
    assert len(result["errors"]) == 100
    assert result["errors"][-1]["code"] == "error_limit_reached"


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
        DemandObservation(resort="formigal", day=target, zone="Anayet", activity="rental", visitors=9000, open=True),
        DemandObservation(resort="formigal", day=target + timedelta(days=7), zone="Anayet",
                          activity="rental", visitors=10000, open=True),
    ])
    result = build_workforce_plan(payload)
    period = result["periods"][0]
    assert period["matching_history_count"] == 3
    assert period["expected_visitors"]["p50"] == 120


def test_rolling_backtest_returns_predictions_globally_chronological():
    mondays = [date(2026, 12, 7) + timedelta(days=7 * i) for i in range(5)]
    rows = []
    for zone in ("Anayet", "Portalet"):
        rows.extend(
            DemandObservation(resort="formigal", day=day, zone=zone, activity="rental", visitors=100 + i, open=True)
            for i, day in enumerate(mondays)
        )
    result = build_rolling_backtest(rows)
    ordered = [(item["day"], item["zone"]) for item in result["predictions"]]
    assert ordered == sorted(ordered)


def test_rolling_backtest_rejects_duplicate_business_keys_without_deduping():
    day = date(2026, 12, 7)
    rows = [
        DemandObservation(resort="formigal", day=day, zone="Anayet", activity="rental", visitors=100, open=True),
        DemandObservation(resort="formigal", day=day, zone="Anayet", activity="rental", visitors=105, open=True),
    ]
    result = build_rolling_backtest(rows)
    assert result["status"] == "invalid_duplicate_observations"
    assert result["prediction_count"] == 0
    assert result["predictions"] == []
    assert result["metrics"] is None


def test_rolling_backtest_enforces_input_limit():
    rows = [
        DemandObservation(resort="formigal", day=date(2020, 1, 6) + timedelta(days=7 * i),
                          zone="Anayet", activity="rental", visitors=100, open=True)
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


def test_input_contract_rejects_extra_fields_and_coercion():
    row = {
        "day": date(2026, 12, 1), "resort": "formigal", "zone": "Anayet", "activity": "rental",
        "visitors": 120, "open": True,
    }
    with pytest.raises(ValidationError):
        DemandObservation.model_validate({**row, "unexpected": "value"})
    with pytest.raises(ValidationError):
        DemandObservation.model_validate({**row, "visitors": "120"})
    with pytest.raises(ValidationError):
        DemandObservation.model_validate({**row, "open": "false"})


def test_input_contract_strips_strings_and_rejects_blank_values():
    row = DemandObservation(resort="formigal", 
        day=date(2026, 12, 1), zone="  Anayet  ", activity=" rental ",
        visitors=120, open=True)
    assert row.zone == "Anayet"
    assert row.activity == "rental"
    with pytest.raises(ValidationError):
        DemandObservation(resort="formigal", 
            day=date(2026, 12, 1), zone="   ", activity="rental", visitors=120, open=True)


def test_input_contract_rejects_non_finite_and_coerced_numeric_values():
    with pytest.raises(ValidationError):
        PlanningPeriod(resort="formigal", 
            day=date(2027, 1, 4), zone="Anayet", activity="rental",
            scenario_multiplier=float("nan"),
        )
    with pytest.raises(ValidationError):
        PlanningPeriod(resort="formigal", 
            day=date(2027, 1, 4), zone="Anayet", activity="rental",
            scenario_multiplier="1.0",
        )
    with pytest.raises(ValidationError):
        StaffingStandard(resort="formigal", 
            zone="Anayet", activity="rental",
            visitors_per_worker_per_shift=float("inf"),
            shift_hours=8, loaded_hourly_cost_eur=18,
        )


def test_workforce_plan_rejects_duplicate_planning_periods():
    payload = _payload()
    payload.periods.append(payload.periods[0].model_copy())
    with pytest.raises(ValidationError, match="periods must be unique"):
        WorkforcePlanRequest.model_validate(payload.model_dump())
