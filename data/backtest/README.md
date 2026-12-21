# Legacy backtest intake — deprecated

This folder belongs to the original lightweight backtest helper and is **not an accepted scientific-validation workflow**. Do not use the legacy `model_depth_cm` or `model_ros_probability` columns in `observations.template.csv` to establish model skill, calibration, or independent validation.

Use the controlled pipeline documented at [docs/validation/independent_backtest/README.md](../../docs/validation/independent_backtest/README.md). It requires independently sourced in-situ observations and an archived forecast dataset, with source identity, licence, timestamps, hashes, station coordinates/CRS, QC and leakage-safe joins. The current repository report is `NO_EVALUABLE` with 0 compatible forecast-observation pairs.

Do not place restricted raw datasets in Git. Do not substitute reanalysis, synthetic data, demo fixtures, annual aggregates, or model-generated values for archived forecasts or independent observations.
