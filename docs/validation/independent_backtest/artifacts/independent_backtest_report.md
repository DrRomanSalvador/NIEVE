# Independent backtest report

Generated (UTC): 2026-12-17T11:52:25+00:00
Result: **NO_EVALUABLE** (N pairs = 0)

## States

| State | Status | Reason |
|---|---|---|
| IMPLEMENTED | ACHIEVED | pipeline code and tests present in scripts/independent_backtest |
| DATA_READY | BLOCKED | 0 compatible pairs (min 30); provenance ok=False |
| PRECALIBRATION_BACKTESTED | BLOCKED | no real paired data |
| CALIBRATED | BLOCKED | no calibration fit performed by this pipeline; requires frozen train split and separate approval |
| SEALED_OOS_EVALUATED | BLOCKED | requires a sealed hold-out frozen before calibration; none exists |
| VALIDATED_FOR_SCOPE | BLOCKED | requires SEALED_OOS_EVALUATED and a declared scope; blocked |

## Blockers

- `NO_STATION_REGISTRY`
- `NO_OBSERVATIONS_PROVIDED`
- `NO_FORECAST_ARCHIVE_PROVIDED`
- `NO_COMPATIBLE_FORECAST_OBSERVATION_PAIRS`

## Inputs


Report SHA-256: `4511968d49e169167fabfe9beb4b4b7702bbaba7356ccf32125f7df8990a2467`

Reanalysis (CERRA/ERA5), fixtures, synthetic data, annual aggregates and inventory metadata are never used as observations or forecasts.
