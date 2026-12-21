"""Evidence-labelled demand planning and temporal validation primitives for NieveOps.

The current estimator is a transparent historical weekday baseline. It is not a
trained weather-sensitive demand model and must not be presented as one.
"""
import bisect
import csv
import io
import httpx
import json
import os
import secrets
from collections import defaultdict
from datetime import date, datetime, timezone
from math import ceil, isfinite
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, File, Header, HTTPException, UploadFile
from pydantic import BaseModel, ConfigDict, Field, model_validator

def require_operations_key(x_operations_key: str | None = Header(default=None, alias="X-Operations-Key")):
    expected = os.getenv("NIEVE_OPERATIONS_API_KEY", "")
    if len(expected) < 32:
        raise HTTPException(status_code=503, detail="operations_api_not_configured")
    if not x_operations_key or not secrets.compare_digest(x_operations_key, expected):
        raise HTTPException(status_code=401, detail="operations_api_unauthorized")


router = APIRouter(
    prefix="/api/v1/operations",
    tags=["operations-planning"],
    dependencies=[Depends(require_operations_key)],
)
MIN_MATCHING_HISTORY = 3

IAEST_CONTEXT_PATH = Path(__file__).resolve().parent / "data" / "iaest_context.json"
WEATHER_CONTEXT_PATH = Path(__file__).resolve().parent / "data" / "weather_context.json"


def load_iaest_tourism_context() -> dict:
    """Load a published regional tourism snapshot without converting it to resort visits."""
    try:
        context = json.loads(IAEST_CONTEXT_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=503, detail="iaest_context_unavailable") from exc
    source = context.get("source", {})
    if (
        context.get("schema_version") != "1.0.0"
        or source.get("id") != "iaest_tourism_context"
        or source.get("geographic_scope") != "Pirineo aragonés"
        or source.get("reference_period") != "2026-03"
        or not isinstance(context.get("categories"), list)
        or len(context["categories"]) != 4
    ):
        raise HTTPException(status_code=503, detail="iaest_context_contract_invalid")
    context["interpretation"] = (
        "Regional monthly accommodation indicators only. Not Formigal/Panticosa skier visits, "
        "daily resort demand, lift usage or a workforce forecast. Do not feed these values "
        "into station-level staffing calculations without a separately validated model."
    )
    return context


@router.get("/tourism-context")
def get_iaest_tourism_context() -> dict:
    return load_iaest_tourism_context()


def load_weather_context() -> dict:
    """Load an attributed, short-lived editorial forecast without promoting it to observations."""
    try:
        context = json.loads(WEATHER_CONTEXT_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=503, detail="weather_context_unavailable") from exc
    source = context.get("source", {})
    forecast = context.get("regional_forecast", {})
    if (
        context.get("schema_version") != "1.0.0"
        or context.get("status") != "REFERENCE_ONLY"
        or source.get("id") != "nevasport_joseba_forecast"
        or source.get("valid_from") != "2026-12-19"
        or source.get("valid_until") != "2026-12-23"
        or source.get("forecast_skill_validation") != "NOT_BACKTESTED"
        or forecast.get("snow_accumulation_cm", {}).get("formigal", {}).get("min") != 100
        or forecast.get("snow_accumulation_cm", {}).get("panticosa", {}).get("approx") != 100
        or context.get("secondary_source", {}).get("status") != "UNVERIFIED"
    ):
        raise HTTPException(status_code=503, detail="weather_context_contract_invalid")
    context["interpretation"] = (
        "External editorial forecast only. Values are forecasts, not observed snowfall or snow depth. "
        "The forecast skill has not been independently backtested. This context must not feed operational alerts, snowmaking, opening decisions or workforce calculations."
    )
    return context


@router.get("/forecast-context")
def get_weather_forecast_context() -> dict:
    return load_weather_context()


FORMIGAL_WEATHER_FEED_URL = "https://formigal-weather.onrender.com/published.json"
FORMIGAL_WEATHER_MAX_AGE_SECONDS = 6 * 60 * 60
FORMIGAL_WEATHER_POINT = (42.7771, -0.3593, 1800.0)
FORMIGAL_WEATHER_COLS = [
    "Tmin_C", "Tmax_C", "precip_mm", "lluvia_mm", "nieve_cm",
    "viento_max_kmh", "racha_max_kmh", "viento_dir_grados",
    "isocero_min_m", "isocero_max_m",
]


def _valid_weather_number(value) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    if isinstance(value, int):
        return abs(value) <= 1_000_000_000
    return isfinite(value) and abs(value) <= 1_000_000_000


def _parse_feed_timestamp(value: str) -> datetime:
    if not isinstance(value, str):
        raise ValueError("generated_utc_missing")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("generated_utc_must_be_offset_aware")
    return parsed.astimezone(timezone.utc)


async def load_formigal_weather_snapshot() -> dict:
    """Fetch the published feed on demand; never fall back to a stale local snapshot."""
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(12.0), follow_redirects=True) as client:
            response = await client.get(
                FORMIGAL_WEATHER_FEED_URL,
                headers={"Accept": "application/json", "Cache-Control": "no-cache", "Pragma": "no-cache", "User-Agent": "NIEVE/1.0 (Formigal forecast attribution)"},
            )
            response.raise_for_status()
            payload = response.json()
        if not isinstance(payload, dict):
            raise ValueError("feed_root_must_be_object")
        generated = _parse_feed_timestamp(payload.get("generated_utc"))
        now = datetime.now(timezone.utc)
        age = (now - generated).total_seconds()
        if age < -300:
            raise ValueError("feed_timestamp_in_future")
        if age > FORMIGAL_WEATHER_MAX_AGE_SECONDS:
            raise ValueError("feed_stale_over_6h")
        models = payload.get("models")
        point = payload.get("point")
        if payload.get("cols") != FORMIGAL_WEATHER_COLS:
            raise ValueError("feed_columns_contract_invalid")
        if (
            not isinstance(point, list) or len(point) != 3
            or any(not _valid_weather_number(v) for v in point)
            or not -90 <= point[0] <= 90 or not -180 <= point[1] <= 180
            or not -500 <= point[2] <= 9000
            or abs(point[0] - FORMIGAL_WEATHER_POINT[0]) > 0.001
            or abs(point[1] - FORMIGAL_WEATHER_POINT[1]) > 0.001
            or abs(point[2] - FORMIGAL_WEATHER_POINT[2]) > 1
        ):
            raise ValueError("feed_point_contract_invalid")
        if not isinstance(models, dict) or not models:
            raise ValueError("feed_schema_invalid")
        dates = set()
        for name, model in models.items():
            if not isinstance(model, dict) or not isinstance(model.get("days"), dict):
                raise ValueError("model_contract_invalid")
            model_retrieved = _parse_feed_timestamp(model.get("retrieved_utc"))
            model_age = (now - model_retrieved).total_seconds()
            if model_age < -300:
                raise ValueError("model_feed_timestamp_in_future")
            if model_age > FORMIGAL_WEATHER_MAX_AGE_SECONDS:
                raise ValueError("model_feed_stale_over_6h")
            for day, values in model["days"].items():
                if not isinstance(day, str):
                    raise ValueError("forecast_date_invalid")
                datetime.strptime(day, "%Y-%m-%d")
                if not isinstance(values, list) or len(values) != len(FORMIGAL_WEATHER_COLS):
                    raise ValueError("daily_row_contract_invalid")
                dates.add(day)
                for value in values:
                    if value is not None and (
                        not _valid_weather_number(value)
                    ):
                        raise ValueError("non_finite_forecast_value")
                bounds = {
                    0: (-90, 60), 1: (-90, 60),
                    2: (0, 1000), 3: (0, 1000), 4: (0, 1000),
                    5: (0, 250), 6: (0, 350),
                    7: (0, 360), 8: (-500, 9000), 9: (-500, 9000),
                }
                for index, (minimum, maximum) in bounds.items():
                    value = values[index]
                    if value is not None and not minimum <= value <= maximum:
                        raise ValueError("forecast_value_out_of_physical_range")
                if values[7] is not None and not 0 <= values[7] <= 360:
                    raise ValueError("wind_direction_out_of_range")
                if values[0] is not None and values[1] is not None and values[0] > values[1]:
                    raise ValueError("minimum_temperature_exceeds_maximum")
                if values[8] is not None and values[9] is not None and values[8] > values[9]:
                    raise ValueError("freezing_level_range_inverted")
        if not dates or len(dates) > 11:
            raise ValueError("feed_date_coverage_invalid")
        payload["_ingestion"] = {
            "status": "LIVE_FEED",
            "source_url": FORMIGAL_WEATHER_FEED_URL,
            "retrieved_at": now.isoformat(),
            "generated_utc": generated.isoformat(),
            "age_seconds": int(age),
            "freshness": "FRESH",
            "max_age_seconds": FORMIGAL_WEATHER_MAX_AGE_SECONDS,
            "automated_refresh": False,
            "commercial_use_status": "UNVERIFIED",
            "commercial_use_note": "Open-Meteo Free API is restricted to non-commercial use. The portal's API plan and authority to redistribute for commercial use are unknown; this feed is not commercially cleared.",
            "note": "Fetched on request; this endpoint does not run a background scheduler.",
        }
        return payload
    except (httpx.HTTPError, ValueError, TypeError, KeyError) as exc:
        raise HTTPException(status_code=503, detail="formigal_weather_live_feed_unavailable_or_invalid") from exc


@router.get("/formigal-weather-snapshot")
async def get_formigal_weather_snapshot() -> dict:
    return await load_formigal_weather_snapshot()



class StrictInputModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class DemandObservation(StrictInputModel):
    day: date
    resort: Literal["formigal", "panticosa"]
    zone: str = Field(min_length=1, max_length=80)
    activity: str = Field(min_length=1, max_length=80)
    visitors: int = Field(ge=0, le=1_000_000_000, strict=True)
    open: bool = Field(strict=True)
    capacity: int | None = Field(default=None, ge=1, le=1_000_000_000, strict=True)


class PlanningPeriod(StrictInputModel):
    day: date
    resort: Literal["formigal", "panticosa"]
    zone: str = Field(min_length=1, max_length=80)
    activity: str = Field(min_length=1, max_length=80)
    scenario_multiplier: float = Field(default=1.0, ge=0.5, le=1.5, strict=True, allow_inf_nan=False)


class StaffingStandard(StrictInputModel):
    resort: Literal["formigal", "panticosa"]
    zone: str = Field(min_length=1, max_length=80)
    activity: str = Field(min_length=1, max_length=80)
    visitors_per_worker_per_shift: float = Field(ge=0.001, le=100000, strict=True, allow_inf_nan=False)
    minimum_workers: int = Field(default=0, ge=0, le=10000, strict=True)
    shift_hours: float = Field(gt=0, le=24, strict=True, allow_inf_nan=False)
    loaded_hourly_cost_eur: float = Field(ge=0, le=100000, strict=True, allow_inf_nan=False)


class WorkforcePlanRequest(StrictInputModel):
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


class WorkforceHistoryRequest(StrictInputModel):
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
    resort_costs = {
        resort: {"p50": 0.0, "p90": 0.0}
        for resort in ("formigal", "panticosa")
    }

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
        resort_costs[period.resort]["p50"] += costs["p50"]
        resort_costs[period.resort]["p90"] += costs["p90"]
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
    coverage_by_resort = {}
    for resort in ("formigal", "panticosa"):
        resort_periods = [x for x in results if x["resort"] == resort]
        resort_valid = [x for x in resort_periods if x["status"] == "scenario_baseline_available"]
        coverage_by_resort[resort] = {
            "status": "scenario_plan_available" if resort_valid else "abstained",
            "total_periods": len(resort_periods),
            "periods_with_recommendations": len(resort_valid),
            "periods_without_recommendations": len(resort_periods) - len(resort_valid),
        }
    return {
        "status": "scenario_plan_available" if valid else "abstained",
        "product": "NieveOps workforce planning",
        "planning_method": "historical_same_weekday_baseline_plus_explicit_scenario_multiplier",
        "validated_forecast": False,
        "automatic_assignment": False,
        "total_periods": len(results),
        "periods_with_recommendations": len(valid),
        "coverage_by_resort": coverage_by_resort,
        "periods": results,
        "aggregate_cost_eur": {"p50": round(total_p50_cost, 2), "p90": round(total_p90_cost, 2)},
        "aggregate_cost_interpretation": (
            "Arithmetic sums of period-level P50/P90 staffing-cost estimates; "
            "not portfolio-level quantiles and not adjusted for dependence across periods."
        ),
        "sum_of_period_cost_quantiles_by_resort_eur": {
            resort: {quantile: round(value, 2) for quantile, value in costs.items()}
            for resort, costs in resort_costs.items()
        },
        "limitations": [
            "This endpoint does not ingest live weather or snow forecasts.",
            "Scenario multipliers are explicit client assumptions, not learned weather effects.",
            "Recommendations require client-approved productivity, minimum staffing and loaded-cost inputs.",
            "The historical baseline is not a validated demand forecast and must be backtested before operational use.",
            "Human approval is required; no hiring, dismissal, roster assignment or snowmaking command is executed.",
        ],
    }


def parse_demand_csv(raw: bytes) -> dict:
    """Strict, non-persistent CSV intake for aggregated daily demand observations."""
    try:
        decoded = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return {"status": "rejected", "errors": [{"row": 0, "code": "invalid_utf8"}], "observations": []}

    reader = csv.DictReader(io.StringIO(decoded))
    if not reader.fieldnames:
        return {"status": "rejected", "errors": [{"row": 1, "code": "missing_header"}], "observations": []}
    headers = [header.strip() if header else "" for header in reader.fieldnames]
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
    for row_number, raw_row in enumerate(reader, start=2):
        if row_number > 20001:
            errors.append({"row": row_number, "code": "row_limit_exceeded", "maximum": 20000})
            break
        if None in raw_row:
            errors.append({"row": row_number, "code": "extra_columns"})
            continue
        try:
            values = {key.strip(): value for key, value in raw_row.items()}
            open_value = (values.get("open") or "").strip().lower()
            if open_value not in {"true", "false", "1", "0", "yes", "no"}:
                raise ValueError("open_must_be_explicit_boolean")
            capacity_value = (values.get("capacity") or "").strip()
            observation = DemandObservation.model_validate({
                "day": (values.get("day") or "").strip(),
                "resort": (values.get("resort") or "").strip().lower(),
                "zone": (values.get("zone") or "").strip(),
                "activity": (values.get("activity") or "").strip(),
                "visitors": int((values.get("visitors") or "").strip()),
                "open": open_value in {"true", "1", "yes"},
                "capacity": int(capacity_value) if capacity_value else None,
            })
            observations.append(observation)
        except (ValueError, TypeError, KeyError):
            errors.append({"row": row_number, "code": "invalid_observation"})
        except Exception:
            errors.append({"row": row_number, "code": "schema_validation_failed"})
        if len(errors) >= 100:
            errors[-1] = {"row": row_number, "code": "error_limit_reached"}
            break

    if errors:
        return {
            "status": "rejected", "valid_rows_before_rejection": len(observations),
            "error_count": len(errors), "errors": errors[:100], "observations": [],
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
    keys = [(row.resort, row.day, row.zone, row.activity) for row in rows]
    if len(keys) != len(set(keys)):
        return {
            "status": "invalid_duplicate_observations",
            "prediction_count": 0,
            "metrics": None,
            "predictions": [],
            "reason": "Resolve duplicate resort/day/zone/activity keys before backtesting; no silent deduplication is performed.",
        }
    if len(rows) > 5000:
        return {
            "status": "input_limit_exceeded",
            "maximum_rows": 5000,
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

    predictions.sort(key=lambda item: (item["day"], item["resort"], item["zone"], item["activity"]))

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
async def workforce_csv_preview(file: UploadFile = File(...)):
    raw = await file.read(5 * 1024 * 1024 + 1)
    if len(raw) > 5 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="CSV exceeds the 5 MiB limit")
    result = parse_demand_csv(raw)
    if result["status"] == "rejected":
        raise HTTPException(status_code=422, detail=result)
    return result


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
def workforce_plan(payload: WorkforcePlanRequest):
    return build_workforce_plan(payload)


@router.post("/workforce/data-quality")
def workforce_data_quality(payload: WorkforceHistoryRequest):
    return build_workforce_data_quality(payload.history)


@router.post("/workforce/backtest")
def workforce_backtest(payload: WorkforceHistoryRequest):
    return build_rolling_backtest(payload.history)
