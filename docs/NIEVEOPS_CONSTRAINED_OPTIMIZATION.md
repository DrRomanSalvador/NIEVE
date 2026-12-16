# NieveOps constrained optimization API

This document describes two decision-support solvers. Neither endpoint forecasts demand, decides whether a resort should open, assigns named employees, controls snow guns, nor proves financial savings.

## 1. Aggregate workforce allocation

`POST /api/v1/operations/workforce/optimize`

The mixed-integer linear program minimizes:

- loaded labour cost per recommended worker; plus
- the caller-supplied penalty per unit of uncovered workload.

Worker counts are integer variables. A shared `(shift_id, pool_id)` constraint prevents the same declared pool from being allocated more than once across activities in the same shift.

Example:

```json
{
  "pools": [
    {"shift_id": "2027-01-10-AM", "pool_id": "lifts", "available_workers": 12}
  ],
  "demands": [
    {
      "shift_id": "2027-01-10-AM",
      "zone": "Anayet",
      "activity": "lifts",
      "pool_id": "lifts",
      "workload_units": 240,
      "workload_units_per_worker": 20,
      "minimum_workers": 4,
      "maximum_workers": 12,
      "loaded_cost_per_worker_eur": 115,
      "unmet_workload_penalty_eur_per_unit": 500
    }
  ]
}
```

The example values are illustrative only; they are not Aramón staffing standards, observed productivity or measured service-loss costs.

The output is an aggregate headcount recommendation by shift, zone and activity. It is not a named-person roster. Before operational use, the input data and constraints must encode applicable labour law, collective agreements, qualifications, rest periods, availability, shift overlap and service-level requirements. An infeasible or time-limited solve returns no recommendation.

## 2. Snowmaking resource allocation

`POST /api/v1/operations/snowmaking/optimize`

The linear program maximizes the caller-supplied weighted snow-volume target subject to total water and energy budgets and per-slot production caps.

Each slot requires:
- a timezone-aware start and end timestamp;
- a source identifier for the wet-bulb input;
- a production-curve identifier;
- a declared maximum and target production volume;
- water and energy consumption coefficients per cubic metre;
- a priority weight.

Example:

```json
{
  "slots": [
    {
      "slot_id": "sector-a-2027-01-10T00",
      "sector": "Sector A",
      "start_at": "2027-01-10T00:00:00+01:00",
      "end_at": "2027-01-10T04:00:00+01:00",
      "wet_bulb_c": -7.0,
      "wet_bulb_source_id": "forecast-cycle-reference",
      "production_curve_id": "operator-curve-reference",
      "capacity_basis": "operator_approved_curve",
      "maximum_production_m3": 120,
      "target_production_m3": 100,
      "water_m3_per_snow_m3": 0.75,
      "energy_kwh_per_snow_m3": 1.2,
      "priority_weight": 1.0
    }
  ],
  "water_available_m3": 100,
  "permitted_water_limit_m3": 90,
  "energy_available_kwh": 150,
  "energy_budget_kwh": 140
}
```

The example is illustrative, not an actual equipment curve, weather observation, permit or station operating limit.

Important: the API does not calculate snow production from wet-bulb temperature or independently retrieve/verify production curves. `capacity_basis="operator_approved_curve"` is a caller-declared label, not evidence that the referenced curve has been approved. The response therefore sets `operator_curve_reference_verified=false` and labels such a result `optimized_plan_operator_curve_reference_unverified`. Scenario inputs are explicitly labelled `scenario_only_unverified_production_capacity`.

Water and energy constraints in this version are aggregate budgets over all supplied slots. It does not yet model time-varying hydraulic/electrical network constraints, pumping limits, machine-specific curves, overlapping sectors, environmental flow restrictions, pipe pressure, maintenance availability, marginal energy tariffs or measured snow quality. Those constraints must be added from verified station data before this can become an operational snowmaking scheduler.

## 3. Health and validation status

`GET /api/v1/operations/optimization/health`

The health response reports solver availability and explicitly reports `validated_against_operational_outcomes=false` and `automatic_actions=false`.

Automated tests establish that the mathematical formulations respect the supplied constraints on test cases. They do not establish that the supplied productivity, cost, water, energy, wet-bulb or production-curve inputs describe real station operations. There is no production deployment or measured savings claim in this change.

## 4. Minimum evidence required before operational adoption

1. Approved, versioned workload standards by activity, zone and shift, with provenance and effective dates.
2. Actual available headcount by qualification, contract, availability and legally permitted shift.
3. Loaded labour costs and explicitly approved service-level penalties.
4. Machine-level snowmaking curves with manufacturer/operator provenance, operating envelope and version.
5. Metered water/energy availability, legal permits, hydraulic/electrical limits and environmental restrictions by time window.
6. Historical replay against actual rosters, workload, snow production, water and energy consumption.
7. Prospective shadow-mode evaluation and documented human approval before operational decisions.

No endpoint in this change writes to a database or triggers employment/equipment actions.
