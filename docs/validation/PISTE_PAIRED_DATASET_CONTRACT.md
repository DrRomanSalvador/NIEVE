# Per-piste paired dataset contract

This contract defines the minimum admissible unit for an empirical opening
model: one piste, one forecast issue time, one target valid time, one archived
operational NWP forecast available at issue time, and one operator-recorded
piste state at that target time. The target is the reported operational state;
it is not a claim about physical snow continuity, safety, lift operation, or
guaranteed public access.

## Required inputs

A JSONL file contains one row per `piste_id × issue_time × target_time × model_id`.
A sidecar manifest must identify the source, retrieval timestamp, licence,
schema version and SHA-256 of the exact JSONL bytes.

- `forecast.init_time`, `published_at`, `archived_at`, `valid_time`, `lead_hours`,
  `model_id`, `source_id`, `source_record_id` and numeric `features` are mandatory.
- The forecast must have been initialized before publication, published and archived no later than
  `issue_time`; `valid_time` must equal `target_time`; lead must agree
  exactly with init and valid times.
- `label.status` must be explicitly reported by an operator as OPEN, CLOSED,
  PARTIAL or UNKNOWN, with status time, record time, source and source-record ID.
- The binary OPEN/CLOSED target excludes PARTIAL and UNKNOWN by default.
  PARTIAL must never be silently converted to OPEN or CLOSED.
- Optional snow measurements must be explicitly tagged as in-situ, have source
  and record IDs, and have been observed no later than issue time. They are
  predictors only; they do not create an operational label.
- Every timestamp must include a UTC offset or Z. No implicit timezone is used.

## Rejections and reproducibility

Rows with missing provenance, invalid timestamps, forecast leakage, duplicate
keys, invalid feature values or ambiguous labels are rejected with line-level
codes. The output preserves accepted rows, rejection reasons, file hash and
label counts. A zero-row result is `NO_EVALUABLE`, not a model score.

## Example row

```json
{
  "piste_id": "for-001",
  "resort": "Formigal",
  "issue_time": "2026-12-16T09:00:00Z",
  "target_time": "2026-12-16T12:00:00Z",
  "forecast": {
    "model_id": "ECMWF-IFS",
    "init_time": "2026-12-16T00:00:00Z",
    "published_at": "2026-12-16T06:00:00Z",
    "archived_at": "2026-12-16T08:00:00Z",
    "source_id": "ecmwf-archive",
    "source_record_id": "ifs-20261216-00-for001",
    "valid_time": "2026-12-16T12:00:00Z",
    "lead_hours": 12,
    "features": {"temperature_2m_c": -2.0, "precipitation_mm": 1.5}
  },
  "label": {
    "status": "OPEN",
    "status_time": "2026-12-16T12:00:00Z",
    "recorded_at": "2026-12-16T12:05:00Z",
    "source_id": "aramon-daily-part",
    "source_record_id": "part-20261216-for-001"
  },
  "snow_observations": []
}
```

The example is illustrative and is not a real observation or forecast.

## Scientific gates after pairing

A non-empty dataset is not sufficient for calibration. The study must freeze
the target definition, forecast model/version, resort and piste scope, issue
time and horizon. Split by time before fitting, preserve a sealed temporal
holdout, add spatial holdout where generalization across pistes is claimed,
compare with prevalence and persistence baselines, report sample counts and
station/piste-clustered uncertainty, assess calibration (Brier score,
reliability curve, calibration slope/intercept) and discrimination (ROC-AUC
and PR-AUC where estimable). No artifact may be marked
`VALIDATED_FOR_SCOPE` until predeclared acceptance criteria pass on the
sealed holdout. Small or imbalanced samples must produce abstention rather
than an unsupported probability.


## Implemented sealed-holdout evaluator

`scripts/piste_dataset/opening_evaluation.py` scores externally generated per-piste
probabilities against explicit OPEN/CLOSED operator labels. It refuses to score
unless the caller attests that the holdout is sealed, checks the exact requested
horizon and timezone-aware issue/target times, rejects duplicate piste/time
keys and excludes PARTIAL/UNKNOWN labels. It reports Brier score, log loss,
ROC-AUC, average precision (PR-AUC), reliability bins, ECE, calibration
intercept/slope and a piste-cluster percentile bootstrap interval for Brier
score when at least ten piste clusters are available. The bootstrap interval
assumes independent piste clusters.

This evaluator does not fit the predictive model, does not create a sealed
holdout, and does not attest that the supplied predictions were generated
without leakage. Those controls must be established by the data preparation
and study protocol. Metrics from synthetic unit-test fixtures are software
tests only and are not empirical NIEVE results.
