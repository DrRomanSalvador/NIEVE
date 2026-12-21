"""Evidence-labelled demand planning and temporal validation primitives for NieveOps.

The current estimator is a transparent historical weekday baseline. It is not a
trained weather-sensitive demand model and must not be presented as one.
"""
import bisect
import csv
import hashlib
import hmac
import io
import json
import os
import re
from collections import defaultdict
from datetime import date
from math import ceil
from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

router = APIRouter(prefix="/api/v1/operations", tags=["operations-planning"])
MIN_MATCHING_HISTORY = 3
MAX_CSV_BYTES = 5 * 1024 * 1024
MAX_CSV_ROWS = 20000
MAX_CSV_FIELD_CHARS = 65536
_WORKFORCE_BEARER = HTTPBearer(auto_error=False)


def _workforce_key_map() -> dict[str, str]:
    raw = os.getenv("WORKFORCE_API_KEYS_SHA256_JSON", "").strip()
    if not raw:
        raise HTTPException(status_code=503, detail="Workforce API authentication is not configured")
    try:
        configured = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=503, detail="Workforce API key map is invalid") from exc
    if not isinstance(configured, dict) or not configured:
        raise HTTPException(status_code=503, detail="Workforce API key map is empty or invalid")
    result = {}
    for digest, tenant_id in configured.items():
        if not isinstance(digest, str) or re.fullmatch(r"[0-9a-fA-F]{64}", digest) is None:
            raise HTTPException(status_code=503, detail="Workforce API key map contains an invalid digest")
        if not isinstance(tenant_id, str) or not tenant_id.strip() or len(tenant_id.strip()) > 80:
            raise HTTPException(status_code=503, detail="Workforce API key map contains an invalid tenant")
        result[digest.lower()] = tenant_id.strip()
    return result


def require_workforce_tenant(
    credentials: HTTPAuthorizationCredentials | None = Depends(_WORKFORCE_BEARER),
) -> str:
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise HTTPException(
            status_code=401,
            detail="Bearer token required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token_digest = hashlib.sha256(credentials.credentials.encode("utf-8")).hexdigest()
    for configured_digest, tenant_id in _workforce_key_map().items():
        if hmac.compare_digest(token_digest, configured_digest):
            return tenant_id
    raise HTTPException(
        status_code=401,
        detail="Invalid bearer token",
        headers={"WWW-Authenticate": "Bearer"},
    )


class WorkforceInputModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class DemandObservation(WorkforceInputModel):
    day: date
    resort: Literal["formigal", "panticosa"]
    zone: str = Field(min_length=1, max_length=80)
    activity: str = Field(min_length=1, max_length=80)
    visitors: int = Field(ge=0, strict=True)
    open: bool = Field(default=True, strict=True)
    capacity: int | None = Field(default=None, ge=1, strict=True)


class PlanningPeriod(WorkforceInputModel):
    day: date
    resort: Literal["formigal", "panticosa"]
    zone: str = Field(min_length=1, max_length=80)
    activity: str = Field(min_length=1, max_length=80)
    scenario_multiplier: float = Field(default=1.0, ge=0.5, le=1.5, strict=True, allow_inf_nan=False)


class StaffingStandard(WorkforceInputModel):
    resort: Literal["formigal", "panticosa"]
    zone: str = Field(min_length=1, max_length=80)
    activity: str = Field(min_length=1, max_length=80)
    visitors_per_worker_per_shift: float = Field(gt=0, le=100000, strict=True, allow_inf_nan=False)
    minimum_workers: int = Field(default=0, ge=0, le=10000, strict=True)
    shift_hours: float = Field(gt=0, le=24, strict=True, allow_inf_nan=False)
    loaded_hourly_cost_eur: float = Field(ge=0, le=100000, strict=True, allow_inf_nan=False)


class WorkforcePlanRequest(WorkforceInputModel):
    history: list[DemandObservation] = Field(min_length=1, max_length=20000)
    periods: list[PlanningPeriod] = Field(min_length=1, max_length=500)
    staffing_standards: list[StaffingStandard] = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def validate_unique_inputs(self):
        standard_keys = [(x.resort, x.zone, x.activity) for x in self.staffing_standards]
        if len(standard_keys) != len(set(standard_keys)):
            raise ValueError("staffing_standards must be unique by resort, zone and activity")
        period_keys = [(x.resort, x.day, x.zone, x.activity) for x in self.periods]
        if len(period_keys) != len(set(period_keys)):
            raise ValueError("periods must be unique by resort, day, zone and activity")
        history_keys = [(x.resort, x.day, x.zone, x.activity) for x in self.history]
        if len(history_keys) != len(set(history_keys)):
            raise ValueError("history must be unique by resort, day, zone and activity; profile duplicates separately")
        return self


class WorkforceHistoryRequest(WorkforceInputModel):
    history: list[DemandObservation] = Field(min_length=1, max_length=20000)


def _is_censored(row: DemandObservation) -> bool:
    return not row.open or (
        row.capacity is not None and row.visitors >= row.capacity * 0.98
    )


def _quantile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    position = (len(ordered) - 1) * q
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return ordered[lower] * (1.0 - fraction) + ordered[upper] * fraction


def _staff_count(visitors: float, standard: StaffingStandard) -> int:
    return max(standard.minimum_workers, ceil(visitors / standard.visitors_per_worker_per_shift))


def _history_index(rows: list[DemandObservation]):
    index = defaultdict(list)
    for row in rows:
        if not _is_censored(row):
            index[(row.resort, row.zone, row.activity, row.day.weekday())].append((row.day, float(row.visitors)))
    return index


def build_workforce_plan(payload: WorkforcePlanRequest) -> dict:
    history = _history_index(payload.history)
    standards = {(x.resort, x.zone, x.activity): x for x in payload.staffing_standards}
    results = []
    total_p50_cost = 0.0
    total_p90_cost = 0.0

    for period in payload.periods:
        standard = standards.get((period.resort, period.zone, period.activity))
        if standard is None:
            results.append({
                "day": period.day.isoformat(), "resort": period.resort, "zone": period.zone, "activity": period.activity,
                "status": "missing_staffing_standard", "staffing_recommendation": None,
                "reason": "No client-approved productivity and cost standard for this resort/zone/activity.",
            })
            continue

        samples = [
            visitors for observed_day, visitors in history.get((period.resort, period.zone, period.activity, period.day.weekday()), [])
            if observed_day < period.day
        ]
        if len(samples) < MIN_MATCHING_HISTORY:
            results.append({
                "day": period.day.isoformat(), "resort": period.resort, "zone": period.zone, "activity": period.activity,
                "status": "insufficient_matching_history", "matching_history_count": len(samples),
                "minimum_required": MIN_MATCHING_HISTORY, "staffing_recommendation": None,
                "reason": "At least three uncensored observations for the same resort, weekday, zone and activity are required.",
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
            "day": period.day.isoformat(), "resort": period.resort, "zone": period.zone, "activity": period.activity,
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
        "aggregate_cost_eur": {"p50": round(total_p50_cost, 2), "p90": round(total_p90_cost, 2)},
        "limitations": [
            "This endpoint does not ingest live weather or snow forecasts.",
            "Scenario multipliers are explicit client assumptions, not learned weather effects.",
            "Recommendations require client-approved productivity, minimum staffing and loaded-cost inputs.",
            "The historical baseline is not a validated demand forecast and must be backtested before operational use.",
            "Human approval is required; no hiring, dismissal, roster assignment or snowmaking command is executed.",
        ],
    }


def parse_demand_csv(raw: bytes) -> dict:
    """Strict, bounded, non-persistent CSV intake for aggregated demand observations."""
    if len(raw) > MAX_CSV_BYTES:
        return {"status": "rejected", "errors": [{"row": 0, "code": "file_too_large", "maximum_bytes": MAX_CSV_BYTES}], "observations": []}
    try:
        decoded = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return {"status": "rejected", "errors": [{"row": 0, "code": "invalid_utf8"}], "observations": []}

    try:
        reader = csv.DictReader(io.StringIO(decoded), strict=True)
        headers_raw = reader.fieldnames
        raw_rows = list(reader)
    except csv.Error:
        return {"status": "rejected", "errors": [{"row": 0, "code": "invalid_csv_structure"}], "observations": []}

    if not headers_raw:
        return {"status": "rejected", "errors": [{"row": 1, "code": "missing_header"}], "observations": []}
    if len(raw_rows) > MAX_CSV_ROWS:
        return {"status": "rejected", "errors": [{"row": MAX_CSV_ROWS + 2, "code": "row_limit_exceeded", "maximum": MAX_CSV_ROWS}], "observations": []}

    headers = [header.strip() if header else "" for header in headers_raw]
    required = {"day", "resort", "zone", "activity", "visitors", "open"}
    allowed = required | {"capacity"}
    missing = sorted(required - set(headers))
    unknown = sorted(set(headers) - allowed)
    if len(headers) != len(set(headers)):
        return {"status": "rejected", "errors": [{"row": 1, "code": "duplicate_headers"}], "observations": []}
    if missing or unknown:
        return {
            "status": "rejected",
            "errors": [{"row": 1, "code": "invalid_headers", "missing": missing, "unknown": unknown}],
            "observations": [],
        }

    observations = []
    errors = []
    for row_number, raw_row in enumerate(raw_rows, start=2):
        if None in raw_row:
            errors.append({"row": row_number, "code": "extra_columns"})
            continue
        if any(value is None for value in raw_row.values()):
            errors.append({"row": row_number, "code": "missing_columns"})
            continue
        if any(len(value) > MAX_CSV_FIELD_CHARS for value in raw_row.values()):
            errors.append({"row": row_number, "code": "field_too_large"})
            continue
        try:
            values = {key.strip(): value.strip() for key, value in raw_row.items()}
            open_value = values["open"].lower()
            if open_value not in {"true", "false", "1", "0", "yes", "no"}:
                raise ValueError("open_must_be_explicit_boolean")
            capacity_value = values.get("capacity", "")
            observation = DemandObservation.model_validate({
                "day": date.fromisoformat(values["day"]),
                "resort": values["resort"].lower(),
                "zone": values["zone"],
                "activity": values["activity"],
                "visitors": int(values["visitors"]),
                "open": open_value in {"true", "1", "yes"},
                "capacity": int(capacity_value) if capacity_value else None,
            })
            observations.append(observation)
        except (ValueError, TypeError, KeyError, ValidationError):
            errors.append({"row": row_number, "code": "invalid_observation"})
        if len(errors) >= 100:
            errors.append({"row": row_number, "code": "error_limit_reached"})
            break

    if errors:
        return {
            "status": "rejected",
            "valid_rows_before_rejection": len(observations),
            "error_count": len(errors),
            "errors": errors[:100],
            "observations": [],
        }
    if not observations:
        return {"status": "rejected", "errors": [{"row": 0, "code": "no_data_rows"}], "observations": []}
    quality = build_workforce_data_quality(observations)
    return {
        "status": "review_required" if quality["duplicate_key_count"] else "ready_for_review",
        "row_count": len(observations),
        "data_quality": quality,
        "observations": [row.model_dump(mode="json") for row in observations],
        "persistence": "none",
    }


def build_workforce_data_quality(rows: list[DemandObservation]) -> dict:
    keys = [(r.resort, r.day, r.zone, r.activity) for r in rows]
    duplicates = len(keys) - len(set(keys))
    groups = defaultdict(list)
    for row in rows:
        groups[(row.resort, row.zone, row.activity)].append(row)
    return {
        "status": "review_required" if duplicates else "ingestion_profiled",
        "row_count": len(rows),
        "duplicate_key_count": duplicates,
        "closed_row_count": sum(not row.open for row in rows),
        "capacity_censored_row_count": sum(
            row.open and row.capacity is not None and row.visitors >= row.capacity * 0.98
            for row in rows
        ),
        "usable_row_count": sum(not _is_censored(row) for row in rows),
        "date_range": {
            "from": min(row.day for row in rows).isoformat(),
            "to": max(row.day for row in rows).isoformat(),
        },
        "groups": [
            {
                "resort": resort, "zone": zone, "activity": activity, "rows": len(group),
                "usable_rows": sum(not _is_censored(row) for row in group),
                "weekdays_observed": sorted({row.day.weekday() for row in group}),
            }
            for (resort, zone, activity), group in sorted(groups.items())
        ],
        "limitations": [
            "This is structural profiling, not source authentication or proof of completeness.",
            "Duplicate keys are reported, not silently deduplicated.",
            "Capacity censoring uses the declared capacity field and 98% threshold; validate this rule with the data owner.",
        ],
    }


def _quantile_sorted(ordered: list[float], q: float) -> float:
    position = (len(ordered) - 1) * q
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return ordered[lower] * (1.0 - fraction) + ordered[upper] * fraction


def build_rolling_backtest(rows: list[DemandObservation]) -> dict:
    """Expanding-window, strictly chronological backtest of the weekday baseline."""
    if len(rows) > 5000:
        return {
            "status": "input_limit_exceeded",
            "maximum_rows": 5000,
            "prediction_count": 0,
            "metrics": None,
            "predictions": [],
        }

    business_keys = [(row.resort, row.day, row.zone, row.activity) for row in rows]
    duplicate_key_count = len(business_keys) - len(set(business_keys))
    if duplicate_key_count:
        return {
            "status": "duplicate_input_keys",
            "duplicate_key_count": duplicate_key_count,
            "prediction_count": 0,
            "metrics": None,
            "predictions": [],
        }

    grouped = defaultdict(list)
    for row in rows:
        grouped[(row.resort, row.zone, row.activity, row.day.weekday())].append(row)

    predictions = []
    skipped_censored = 0
    skipped_history = 0
    # Stable group ordering makes the backtest response reproducible regardless
    # of the order in which the caller supplied observations.
    for group_key in sorted(grouped):
        group_rows = grouped[group_key]
        group_rows.sort(key=lambda row: row.day)
        sorted_values = []
        index = 0
        while index < len(group_rows):
            target_day = group_rows[index].day
            end = index
            while end < len(group_rows) and group_rows[end].day == target_day:
                end += 1
            same_day_rows = group_rows[index:end]

            # All records for a date are evaluated before any record from that date
            # enters the training history. Duplicate dates cannot leak into each other.
            for target in same_day_rows:
                if _is_censored(target):
                    skipped_censored += 1
                    continue
                if len(sorted_values) < MIN_MATCHING_HISTORY:
                    skipped_history += 1
                    continue
                p10, p50, p90 = (
                    _quantile_sorted(sorted_values, q) for q in (0.10, 0.50, 0.90)
                )
                actual = float(target.visitors)
                predictions.append({
                    "day": target.day.isoformat(), "resort": target.resort, "zone": target.zone, "activity": target.activity,
                    "actual": actual, "p10": p10, "p50": p50, "p90": p90,
                    "absolute_error": abs(actual - p50),
                    "signed_error": p50 - actual,
                    "covered_by_p10_p90": p10 <= actual <= p90,
                    "training_rows": len(sorted_values),
                })

            for row in same_day_rows:
                if not _is_censored(row):
                    bisect.insort(sorted_values, float(row.visitors))
            index = end

    if not predictions:
        return {
            "status": "insufficient_backtest_samples",
            "method": "expanding_window_same_weekday_baseline",
            "prediction_count": 0,
            "skipped_censored_targets": skipped_censored,
            "skipped_insufficient_history": skipped_history,
            "metrics": None,
            "predictions": [],
        }

    actual_total = sum(p["actual"] for p in predictions)
    metrics = {
        "mae_visitors": round(sum(p["absolute_error"] for p in predictions) / len(predictions), 3),
        "bias_visitors_forecast_minus_actual": round(sum(p["signed_error"] for p in predictions) / len(predictions), 3),
        "wape": round(
            sum(p["absolute_error"] for p in predictions) / actual_total, 4
        ) if actual_total else None,
        "p10_p90_empirical_coverage": round(
            sum(p["covered_by_p10_p90"] for p in predictions) / len(predictions), 4
        ),
    }
    return {
        "status": "backtest_completed_descriptive_only",
        "method": "expanding_window_same_weekday_baseline",
        "prediction_count": len(predictions),
        "skipped_censored_targets": skipped_censored,
        "skipped_insufficient_history": skipped_history,
        "metrics": metrics,
        "interpretation": (
            "Historical out-of-sample replay of this baseline only. Results are not evidence "
            "of future performance, weather sensitivity, causal effects or calibrated intervals."
        ),
        "predictions": predictions,
    }


@router.post("/workforce/import/csv/preview")
async def workforce_csv_preview(
    file: UploadFile = File(...),
    tenant_id: str = Depends(require_workforce_tenant),
):
    raw = await file.read(MAX_CSV_BYTES + 1)
    if len(raw) > MAX_CSV_BYTES:
        raise HTTPException(status_code=413, detail="CSV exceeds the 5 MiB limit")
    result = parse_demand_csv(raw)
    if result["status"] == "rejected":
        raise HTTPException(status_code=422, detail=result)
    return {**result, "tenant_id": tenant_id}


@router.get("/workforce/health")
def workforce_planning_health():
    return {
        "status": "available",
        "method": "historical_same_weekday_scenario_baseline",
        "validated_forecast": False,
        "automatic_assignment": False,
        "capabilities": ["scenario_planning", "csv_preview", "data_quality_profile", "rolling_origin_backtest"],
    }


@router.post("/workforce/plan")
def workforce_plan(
    payload: WorkforcePlanRequest,
    tenant_id: str = Depends(require_workforce_tenant),
):
    return {**build_workforce_plan(payload), "tenant_id": tenant_id}


@router.post("/workforce/data-quality")
def workforce_data_quality(
    payload: WorkforceHistoryRequest,
    tenant_id: str = Depends(require_workforce_tenant),
):
    return {**build_workforce_data_quality(payload.history), "tenant_id": tenant_id}


@router.post("/workforce/backtest")
def workforce_backtest(
    payload: WorkforceHistoryRequest,
    tenant_id: str = Depends(require_workforce_tenant),
):
    return {**build_rolling_backtest(payload.history), "tenant_id": tenant_id}
