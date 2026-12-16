# NieveOps offline optimizer evaluation

This evaluator compares frozen optimizer plans with later recorded operational outcomes. It is an offline evaluation primitive; it is not wired to production endpoints, databases, telemetry or automatic actions.

## Temporal protocol

For every evaluated shift or snowmaking slot:
1. The plan-generation timestamp must precede the event start.
2. The event must start on or after the configured `evaluation_start` holdout boundary.
3. The actual outcome must be recorded no earlier than the event end.
4. Plan and actual rows must have exact, unique matching identifiers.

These checks prevent the evaluator from accepting obvious temporal leakage. They do not prove that the caller's timestamps or records are authentic, nor that plans were generated without access to future information upstream. The evaluator does not create a training set; callers must freeze model/optimizer inputs and plan outputs before the holdout begins.

## Workforce inputs and metrics

Join key: `shift_id + zone + activity`.

Each frozen plan row supplies recommended headcount, planned workload, workload capacity per worker, planned loaded labour cost, plan-generation time and shift interval. Each actual row supplies measured workload, actual headcount, served and unmet workload, actual loaded labour cost and recording time. Served plus unmet workload must equal actual workload within a small numerical tolerance.

Reported metrics: workload MAE and signed bias, headcount MAE, fraction of rows under- or overstaffed versus actual headcount, planned aggregate capacity, actual unmet-workload fraction, planned and actual loaded labour cost, and planned-minus-actual cost. Under/overstaffing labels are descriptive comparisons to actual headcount, not proof that the plan caused a service shortfall or excess cost. The cost difference is forecast error only; it is not savings, because no counterfactual is estimated and the evaluator does not establish causal attribution.

## Snowmaking inputs and metrics

Join key: `slot_id + sector`.

Frozen plan rows supply planned snow volume, water and energy, plus generation and slot timestamps. Actual rows supply metered snow volume, water and energy and a post-slot recording timestamp. Reported metrics include production, water and energy MAE, total planned/actual quantities, production bias, and aggregate planned/actual water and energy intensity per cubic metre of snow produced. Intensity is undefined and returned as null when the corresponding total production is zero; it is not calculated by averaging slot-level ratios.

## Evidence and limits

- No bundled demo data or synthetic outcomes are supplied.
- No values are sourced or authenticated by this module; source provenance, meter calibration, completeness, missing intervals and unit conventions remain the data owner's responsibility.
- Each evaluation returns a SHA-256 fingerprint of its canonicalized input payload. It supports reproducibility and comparison of identical inputs; it is not a digital signature, trusted timestamp, source-authentication mechanism or proof that source records are genuine.
- No savings, efficiency improvement, causal effect, operational compliance or forecast skill is claimed.
- The module is not connected to FastAPI routes or production persistence. It is importable for offline tests and controlled analysis.
- A real evaluation requires independently retained, timestamped plans and actual shift/meter records, with a pre-registered holdout period and data-quality review.
