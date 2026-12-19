# DATA-PIPELINE — reproducible raw-to-backtest workflow

## Current gate

`BLOCKED / NO-GO`: no lawful raw historical source files or normalized observation/forecast pairs are present in this branch. The empty manifest is intentional. The pipeline and tests are executable; the tests use synthetic fixtures only and do not produce scientific evidence.

## Files

- `data/raw/manifest.json`: SHA-256/provenance/licence manifest. Each entry must include `file`, `source`, `url`, `downloaded_at`, `license`, `validation_use: true`, explicit boolean `commercial_use`, `unit`, `coverage`, `sha256`. Validation admission and commercial clearance are separate: research/validation may run under a permitted non-commercial licence, but GO remains blocked unless every admitted source permits the intended commercial use.
- `data/raw/`: exact source bytes. Do not commit raw documents unless redistribution is permitted; private raw files can be stored in controlled storage and their immutable checksum recorded.
- `data/normalized/observations.csv`: normalized long table. Canonical units: cm, kg/m3, mm, degC, m/s, W/m2, m, or 1 for event/probability.
- `backend/app/data_to_validation.py`: fail-closed evaluator, coverage/QC summary and SVG diagnostics when matched independent pairs exist.
- `backend/tests/test_data_to_validation.py`: deterministic tests for checksums, missing values, forward temporal split, baselines and ROS metrics.

## Execution

From repository root:

```bash
cd backend
python -m app.data_to_validation --holdout-season 2025-2026
pytest -q tests/test_data_to_validation.py
```

The CLI writes `data/validation/backtest.json`, a station/time/variable/source/QC coverage summary, and (only when real matched pairs exist) `data/validation/plots/snow-depth-series.svg` plus `snow-depth-absolute-errors.svg`. It exits 2 while the evidence gate is blocked. Run it from the repository root with `PYTHONPATH=backend python -m app.data_to_validation --holdout-season 2025-2026` if preferred.

## Required normalized records

Every row includes station ID, valid time (timezone-aware ISO 8601), variable, numeric value or blank, canonical unit, source, licence, retrieval timestamp, quality flag, record type, explicit source type, issue time for forecasts, and hydrological season. Source types are `in_situ_observation`, `operator_observation`, `reanalysis`, `satellite_derived`, `forecast` or `model_output`. Observations and forecasts remain separate. Reanalysis and satellite-derived records are never accepted as ground-truth labels. Every matched forecast must come from a different provider identifier than the in-situ/operator observation. Blank values remain missing. Rejected/missing QC rows are not used in metrics.

For snow-depth forecasts, the evaluator requires a matching observation at the same station and valid time, a persistence observation with valid time before and retrieval time no later than forecast issue time, and a climatology calculated only from earlier training seasons. The holdout season is forward in time and never randomly split. ROS requires observed `ros_event` labels paired to forecast `ros_probability`; event labels must come from observations, not inferred forecasts.

## Interpretation

MAE/RMSE/bias are in centimetres for the canonical snow-depth target. ROS precision/recall/false positives, Brier score and 10-bin reliability summary with expected calibration error are emitted only when paired event observations and probabilities exist. GO additionally requires at least two prior training seasons and a lower model MAE than at least one baseline. A missing metric is null/not calculable, never zero. Reanalysis and satellite products may be covariates or independent comparisons, but not in-situ snow-depth labels. One spatial point does not validate all pistes or both resorts.
