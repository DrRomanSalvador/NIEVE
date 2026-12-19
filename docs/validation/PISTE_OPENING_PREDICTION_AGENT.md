# Per-piste opening prediction — isolated agent deliverable

## Scope

This change adds a standalone, fail-closed prediction primitive. It does not change FastAPI routes, database schemas, migrations, catalogue data, the physical snow model, production configuration, or Railway.

The target event is explicitly **the operator-reported status OPEN at a specified valid time**. It is not a probability of physical snow continuity, safety, lift operation, or guaranteed access. PARTIALLY_OPEN and CLOSED labels must be represented distinctly in the training dataset; this binary event target must not silently collapse them without a preregistered labeling policy.

## Prediction contract

A per-piste output is available only when all of the following hold:

- A calibration artifact declares VALIDATED_FOR_SCOPE and a sealed external holdout.
- Dataset and validation-report SHA-256 references are present.
- The piste, resort and exact forecast horizon belong to the artifact's declared scope.
- Input timestamps are timezone-aware and strictly respect the forecast issue-time cutoff.
- Feature/source manifests and the raw model score are valid.
- The isotonic calibration map is finite, bounded, and monotone.

Otherwise the module returns NOT_EVALUABLE with null probabilities and a machine-readable abstention reason. It never substitutes zero or an ensemble frequency for an opening probability.

## Current evidence limitation

The repository's current evidence does not establish a validated opening model. Issue #100 records the need to recover dated Aramón piste labels and verify identity/history. Issue #115 requires independent temporal and spatial evaluation and a sealed holdout. The currently documented SAIH/ERHIN gaps do not provide a complete per-piste operational label dataset. Therefore this deliverable does not create an empirical calibrator or claim predictive skill.

## Tests

The tests in backend/tests/piste_opening/test_prediction.py cover calibrated mapping, abstention, validation/holdout gates, scope and horizon restrictions, timezone and leakage checks, manifest hashes, monotonicity, probability bounds, duplicate IDs and batch cardinality.

## Integration boundary

The module is intentionally not wired to an API endpoint. API wiring requires the integration architect to approve and freeze the API contract (draft PR #148 at implementation time). Production activation additionally requires real per-piste labels, preregistered event/acceptance definitions, an independently fitted calibration artifact, and a sealed OOS report. No migration or Railway change is part of this agent's authority.
