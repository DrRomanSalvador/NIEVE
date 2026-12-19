# ERHIN annual snowfall baseline — 15 December 2026

## Scope

Reproducible out-of-sample baseline over the published annual snowfall-accumulation table for 10 ERHIN telenivometers and six years (2008–2013), DOI 10.18172/cig.3042.

Target variable: annual accumulated snowfall derived by the paper from daily snow-depth changes, in cm. It is not maximum snow depth, SWE, snowpack state, or piste-level snow depth.

The paper describes 15-minute source measurements and a daily 23:45 snow-depth series. The published table contains annual aggregates. The paper reports filling less than 5% of gaps for retained stations using nearby correlated telenivometers (r > 0.8). These are published, processed observations, not untouched raw sensor data.

## Splits and baselines

| Evaluation | Holdout | Predictor | n | MAE | RMSE | Bias |
|---|---|---|---:|---:|---:|---:|
| Temporal rolling-origin | 2012 and 2013; each station's prior years only | Mean annual accumulation at the same station from earlier years | 20 | 185.083 cm | 215.731 cm | -185.083 cm |
| Spatial leave-one-station-out | All six years; target station excluded | Inverse-distance weighted mean of the three nearest other stations in the same year | 60 | 184.393 cm | 220.844 cm | +6.486 cm |
| Combined spatiotemporal holdout | 2012 and 2013; target station and target year excluded from predictors | Inverse-distance weighted mean of three nearest stations' climatology from prior years only | 20 | 222.050 cm | 276.796 cm | -176.465 cm |

Metrics are calculated on the published annual accumulation values in `data/erhin_published_annual_accumulation_2008_2013.json` by `scripts/backtest_erhin_annual_accumulation_baseline.py`. The CI artifact was produced by run 49588443910 at head SHA `c74814e748d46dcc19bfda3229ded833ed81a1bd`.

## Interpretation

- The temporal climatology baseline systematically underestimates the two held-out years; its bias equals its MAE because every held-out station-year is above its training-period station mean.
- Spatial interpolation has lower bias but still large absolute error. It uses other stations' observations from the same year, so it is a spatial interpolation reference, not a forecast available in advance.
- The combined spatiotemporal baseline is the strictest split here and performs worse than the other two simple references.
- These results establish a reproducible observational benchmark and expose substantial interannual/spatial variability. They do **not** demonstrate ECMWF forecast skill or the skill of a snowpack-evolution model.

## What remains unvalidated

No archived ECMWF forecast runs are paired with the 2008–2013 observations. No hourly/daily independent SWE or snow-depth time series has been ingested for N003/N004. The 2013/14 field campaigns have two dates but no verified GIS point joins. Therefore this benchmark cannot validate snow-depth evolution, melt, rain-on-snow, SWE, density, or piste-level conditions.

Do not calibrate or integrate the physical snowpack model from this benchmark alone. The model still requires temporally paired archived forecasts and independent observations, a frozen temporal holdout, a frozen spatial holdout, and comparison against persistence/climatology and uncalibrated NWP.
