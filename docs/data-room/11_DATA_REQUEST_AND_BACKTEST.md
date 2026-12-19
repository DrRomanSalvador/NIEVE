# Data acquisition and executable backtest

The formal request pack is at repository root in `DATA_REQUEST_PACK.md`. It contains separate draft requests for MITECO/ERHIN, CHE-SAIH and Aramón. They are prepared but not sent. No response, dataset, licence or authorization is claimed.

The reproducible script is `scripts/backtest_nieve.py`. It:
- requires an explicit CSV input and schema;
- filters to independent, accepted/valid/validated observations;
- sorts by timestamp and holds out the latest season;
- computes MAE/RMSE/bias for model, persistence and training-season climatology;
- computes ROS precision/recall for model and the same two baselines when labels/probabilities exist;
- leaves unavailable metrics null and never imputes missing values;
- exits non-zero with `dataset no disponible` if data are absent, empty, ineligible or the temporal split cannot be formed.

The script has not been run on real data because no independent dataset is available. The n=20 auxiliary annual hindcast described in PR #190 is not a daily predictor validation.
