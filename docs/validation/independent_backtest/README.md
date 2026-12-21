# Independent backtest pipeline (issue #115)

Code: `scripts/independent_backtest/` (isolated; imports nothing from `backend/app`).
Tests: `backend/tests/independent_backtest/` (synthetic fixtures built in memory, never reported as results).
Artifacts: `docs/validation/independent_backtest/artifacts/`.

## What this is, and is not

| Level | Meaning | State now |
|---|---|---|
| Pipeline implemented | Code, schemas, joins, splits, metrics, report, tests exist and pass | IMPLEMENTED = achieved |
| Real data ready | Real in-situ observations and an archived forecast set, with provenance, give at least 30 compatible pairs across at least 3 distinct stations | DATA_READY = BLOCKED |
| Empirical pre-calibration backtest | Raw archived forecasts scored against later observations with at least one valid rolling-origin temporal holdout | PRECALIBRATION_BACKTESTED = BLOCKED |
| Calibration | A correction fitted on a frozen train split | CALIBRATED = BLOCKED (not performed) |
| Sealed out-of-sample | Hold-out frozen before calibration, scored once | SEALED_OOS_EVALUATED = BLOCKED |
| Validated for scope | Sealed OOS evidence for a declared scope | VALIDATED_FOR_SCOPE = BLOCKED |

Running the pipeline with the data available today returns `NO_EVALUABLE`
(`artifacts/independent_backtest_report.json`). That is the correct output, not a failure.
No skill, accuracy or calibration claim follows from this PR.

## Source trust gate

Sidecar metadata and a matching SHA-256 establish file integrity and traceability,
not source authenticity, licence entitlement, or that records are genuinely
operational/in-situ. Therefore an empirical claim additionally requires an exact
match against `TRUSTED_SOURCE_REGISTRY` in `scripts/independent_backtest/schema.py`:
source ID, exact dataset URL, exact licence and dataset kind. The registry is
intentionally empty until each dataset has been independently reviewed and its
reuse terms verified. A user cannot self-promote a dataset by editing its
sidecar. Unregistered inputs may exercise the calculation path, but the result
is labelled `UNVERIFIED_INPUTS_DESCRIPTIVE_ONLY`; `DATA_READY` and
`PRECALIBRATION_BACKTESTED` remain blocked and empirical claims remain false.
Synthetic tests explicitly assert this behaviour.

## Inputs accepted

- Observations: official CSV/JSON export (SAIH/CHE, ERHIN) plus sidecar metadata with `source_id`, `source_url`,
  `retrieved_at_utc`, `license`, `sha256` (checked against the file), `variable`, `unit`, `timezone` (needed for naive
  timestamps; ambiguous/nonexistent DST wall times are rejected), optional `available_at` column (when observations
  became available to forecasters), `observation_kind = in_situ_observation`, optional `qc_ok_values`. Rows with non-OK QC are rejected.
- Station registry: `station_id`, coordinates with explicit CRS, `elevation_m`, optional `resort`.
- Forecast archive: see `FORMATS.md`. Reanalysis (CERRA, ERA5), synthetic, demo, fixture, annual-aggregate sources are refused by name and by kind.

## Join and leakage rules

- Join key is the exact `station_id`. Distance (default 1000 m geodesic, WGS84) and elevation (default 150 m) tolerances are extra checks; proximity alone never joins.
- `valid_time = init + lead` exactly; the observation time must equal `valid_time` (tolerance 0 s by default).
- A forecast record must have `published_at_utc` between initialization and valid time. The independent archive capture `archived_at_utc` must be no earlier than publication and strictly earlier than observation availability. The observation adapter accepts an `available_at` column; if absent, `valid_time` is used as a conservative proxy. Equality is excluded. Publication time and archive-capture time are distinct and both are retained.
- Forecast duplicates collapse only when value, valid time, coordinates, elevation, archive time and source all agree; conflicting metadata/values and duplicate station IDs are excluded as ambiguous. Identical observation duplicates collapse; conflicting observation values are excluded.
- DATA_READY requires at least 30 compatible pairs across at least 3 distinct stations. PRECALIBRATION_BACKTESTED additionally requires at least one valid rolling-origin temporal holdout; otherwise results are labelled `DESCRIPTIVE_ONLY_NO_TEMPORAL_HOLDOUT`, not a backtest. Rolling-origin folds train only on pairs verifying before the first test init; each retained test fold requires at least 10 pairs across at least 3 stations (configurable explicitly), and leave-one-station-out plus a hash-frozen spatial holdout assert train/test station disjointness.
- Metrics: MAE, RMSE, bias, always with N; 95% MAE interval only when N >= 30 and at least 10 station clusters, using station-cluster bootstrap (retains within-station temporal dependence; assumes independent station clusters). Otherwise the interval is withheld. Skill vs a declared baseline model only on identical keys with N >= 30.
- Aggregation: resort, station, 500 m altitude band, lead, variable, season.

The 30-pair/3-station readiness gate, 10-pair/3-station test-fold gate and
10-pair training minimum are conservative engineering admission rules for
this implementation, not a formal power calculation. They do not establish
that the sample is adequate for all resorts, variables, seasons, leads or
operational decisions; those scopes require predeclared study-specific design
and independent review.

## Reproduce

```
cd backend && pytest -q tests/independent_backtest
cd ..
python -m scripts.independent_backtest.audit_erhin_sources --out-dir docs/validation/independent_backtest/artifacts
python -m scripts.independent_backtest.runner --out-dir docs/validation/independent_backtest/artifacts \
   --source-audit docs/validation/independent_backtest/artifacts/erhin_source_audit.json
```

## Source audit result (2026-12-17, this run)

See `artifacts/erhin_source_audit.json` (hashes, timestamps, URLs, CRS, fields).

- The four ZIP URLs answer HTTP 200 `text/html` (3401-3415 bytes): a download form with an ALTCHA proof-of-work widget, not a ZIP. Status `DOWNLOAD_GATED`; the challenge was not solved. ZIP integrity, shapefile CRS and GML schema are therefore **not verified**.
- `robots.txt` of gis.miteco.gob.es was unreachable (connection reset / server disconnected): `UNVERIFIED`.
- As a documented alternative the public OGC WFS of the same publisher gave the point inventory: Pertigas_Erhin 282 features, Telenivometros_Erhin 14, CRS EPSG:4258, 0 invalid geometries, 0 duplicate station numbers. Saved GeoJSON files carry their SHA-256 in the audit. Licence: attribution to MITECO per the repository source register; not re-verified on the description page.
- Coverage within 15 km: Formigal has 4+ poles (nearest MINISTIRIO 3.5 km) and 3 telenivometers; Panticosa has poles (nearest SABOCOS 5.8 km) and BACHIMAÑA_TN/IZAS_TN. Resort reference points are approximate.
- These are location inventories. They contain no snow-depth series and create no observations.
- The 44 field-campaign records already in `data/erhin_field_campaign_2013_2014.json` have no point coordinates and PROVISIONAL status; they were not copied, re-used or joined. 0 eligible pairs.
- SAIH N003/N004: no historical series recovered (earlier probe, 0 observations). The CSV/JSON adapter in `importers.py` is ready for an official CHE/SAIH export.
- No archived forecast set exists (recent ECMWF cycles are not a history of init-time/lead-paired forecasts). CERRA/ERA5 are refused as forecasts.
