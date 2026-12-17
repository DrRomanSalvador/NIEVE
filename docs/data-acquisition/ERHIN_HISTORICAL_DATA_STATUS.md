# ERHIN historical evidence: acquisition and validation status

Status date: 2026-12-17.

## What is publicly documented

MITECO describes a long-running ERHIN programme with a multi-decade snow-monitoring database, field campaigns, telenivometers, snow poles and basin-level snow-resource reporting. Its public materials include a VAFN historical series for 1987-2021 and seasonal/weekly reports. The MITECO cartographic catalogue identifies a network of snow poles and telenivometers; the cartography reuse permission is subject to attribution, while report tables and sensor series have separate terms.

These are distinct products and must not be conflated:

- Field campaign observations: direct snow-depth and density measurements at sampled poles, with campaign dates and spatial support.
- Telenivometer series: continuous station measurements, with station- and variable-specific availability.
- VAFN: basin/sub-basin snow-water-volume estimates, not direct measurements at each piste.
- ASTER/CERRA/other gridded products: modelled or reanalysis estimates, not field observations.

## Live acquisition probe

The read-only ERHIN probe on 2026-12-17 returned:

- 3 MITECO WMS services available.
- WMS GetFeatureInfo queried; 2 features returned.
- 0 exact station matches accepted.
- 44 candidate points unmatched or excluded.
- GML inventory status `ROBOTS_UNVERIFIED`; no GML download was attempted.

The application therefore has not imported the complete pole/telenivometer network from the GML archive. The two WMS feature responses are not sufficient to create an exact station crosswalk.

## Existing annual-accumulation benchmark

The repository contains published annual accumulation aggregates for 10 ERHIN stations over 2008-2013 (60 station-year cases). A CERRA 5 km reanalysis-driven diagnostic was run with full 365-day coverage for the requested daily variables. Its out-of-sample annual-accumulation metrics were:

| Split / model | n | MAE (cm) | RMSE (cm) | Bias (cm) | Correlation |
|---|---:|---:|---:|---:|---:|
| Temporal forward, raw CERRA | 20 | 161.512 | 215.067 | 57.398 | 0.2231 |
| Temporal forward, multivariate | 20 | 148.941 | 176.627 | -100.381 | 0.3796 |
| Spatial leave-one-station-out, raw CERRA | 60 | 150.074 | 205.598 | 56.517 | 0.5081 |
| Spatial leave-one-station-out, multivariate | 50 | 120.140 | 150.846 | 2.064 | 0.5971 |
| Combined spatiotemporal, raw CERRA | 20 | 161.512 | 215.067 | 57.398 | 0.2231 |
| Combined spatiotemporal, multivariate | 20 | 166.212 | 197.342 | -100.352 | 0.1112 |

Interpretation:

- This is a retrospective reanalysis diagnostic against annual accumulation aggregates.
- The spatial split uses same-year observations at other stations; it is not an advance forecast.
- The temporal and combined splits are out-of-sample for the target year; their errors remain large.
- This does not validate snow depth evolution, SWE, melt, rain-on-snow, piste-level conditions or opening probabilities.
- A separate 2014 point comparison returned `NO_VALID_CANDIDATE_SAMPLES`.

## Still required

1. Obtain the official machine-readable ERHIN field-campaign archive or authorized export, including station/pole IDs, campaign timestamps, depth, density and SWE where measured.
2. Obtain an authorized MITECO GIS inventory export or verified robots policy before importing the full network. Do not bypass robots restrictions.
3. Reconcile station identifiers against the official CHE/SAIH inventory; do not join by proximity alone.
4. Import weekly/seasonal VAFN reports as basin-level data with explicit spatial support and source hashes.
5. Build separate temporal and spatial validation sets for direct field observations. Do not use the annual-accumulation benchmark as calibration evidence for the physical snowpack or piste-opening model.

No missing ERHIN measurements have been synthesized or inferred.
