# ECMWF Open Data adapter — P1 L2

## Scope

The adapter retrieves three distinct ECMWF products for the Formigal reference coordinate:

1. IFS deterministic control: `model=ifs`, `stream=oper`, `type=fc`.
2. AIFS Single deterministic: `model=aifs-single`, `stream=oper`, `type=fc`.
3. IFS perturbed ensemble: `model=ifs`, `stream=enfo`, `type=pf`, members 1–50.

The two deterministic products request 2 m temperature, total precipitation, snowfall water equivalent, downward short-wave radiation and 10 m wind components at 6, 12, 24, 48, 72, 96 and 120 hours. The ensemble requests 2 m temperature, total precipitation and snowfall water equivalent at 24 hours for all 50 perturbed members.

All products must resolve to the exact same forecast cycle. A mismatch, stale run, missing deterministic field, incomplete ensemble or nearest grid node beyond 25 km fails closed. No interpolation is performed.

## Provenance and semantics

Each model product retains provider, model family, model id, stream, product type, cycle, retrieval time, transport mirror, lead time, member, parameter, native units, step range, grid point, distance, source-file SHA-256, byte count, licence status and attribution.

IFS and AIFS share the ECMWF provider and are assigned the same dependence group. They are not assumed independent. IFS control and IFS ensemble are one model family.

Accumulated variables (`tp`, `sf`, `ssrd`) retain native GRIB step-range semantics. The adapter does not turn cumulative totals into interval increments. Temperature remains in the source unit (normally K); no silent unit conversion is applied.

The nearest 0.25-degree grid value is regional model output, not a station observation or piste measurement. It is not passed into `engine.simulate`.

## Persistence

The adapter writes to dedicated append-only tables:

- `nwp_forecast_run`: model/product/cycle/source-file provenance.
- `nwp_forecast_value`: member/parameter/lead/value/grid-support records.

The unique keys make repeated captures idempotent. The schema is included in `database/init.sql` and in `database/migrations/20261215_001_nwp_forecasts.sql`.

The selected transport mirror (Google Cloud by default) is persisted per model run; AWS, Azure and the ECMWF portal remain configurable alternatives. The migration is not automatically applied to production. Production has `PERSISTENCE_AUTO_INIT=false`; the NWP feature remains disabled until the schema is applied and verified in a non-production environment.

## Activation controls

- `ECMWF_OPEN_DATA_ENABLED=false` by default.
- Automatic refresh occurs only when both `INGESTION_SCHEDULER_ENABLED=true` and `ECMWF_OPEN_DATA_ENABLED=true`.
- The protected manual ingestion endpoint uses the existing `INGESTION_ADMIN_TOKEN`.
- Missing schema returns `NWP_SCHEMA_MISSING`; it does not attempt DDL or schema initialization.
- No fallback to synthetic data exists in this adapter.

## Licence

ECMWF Open Data real-time IFS/AIFS products are published under CC BY 4.0 together with ECMWF Terms of Use. The licence permits commercial reuse with the required attribution, licence link, modification notice and disclaimer. An official-page text extract and SHA-256 are archived at `docs/legal/ECMWF-OPEN-DATA-TERMS-SNAPSHOT-2026-12-15.md` and the adjacent `.sha256` file. This is a normalized text extract, not a byte-identical HTML/WARC capture. The adapter records `CC_BY_4_0_COMMERCIAL_REUSE_WITH_ATTRIBUTION_TERMS_TEXT_EXTRACT_CAPTURED`; public access and a general licence statement do not bypass the technical, value and dependency activation gates. See the [official ECMWF Open Data page](https://www.ecmwf.int/en/forecasts/datasets/open-data) and [ECMWF data-use terms](https://apps.ecmwf.int/datasets/licences/general/).

Required attribution is carried in each run record and must also be shown in any user-facing product output.

## Verification boundary

Unit tests use synthetic GRIB-decoder fixtures only to verify request construction, cycle alignment, provenance validation, spatial support and 50-member completeness. They are not live-source probes and do not establish forecast skill.

Still required before activation:

- Three successful real downloads on distinct refresh cycles.
- Inspection of real GRIB metadata and source-file checksums.
- Confirmation that IFS/AIFS and IFS ensemble fields are consistently available across the chosen cycles.
- Staging database migration and idempotent persistence test.
- Independent OOS evaluation against station/field observations and persistence/climatology references.

## Live-probe evidence retention

The CI/scheduled probe invokes `scripts/probe_ecmwf_open_data.py` with an explicit raw archive directory. For each of the three products, the adapter copies the downloaded GRIB2 file before its temporary download directory is removed. The probe verifies archived byte length and SHA-256 against the source-file metadata and fails if any of the three raw files is absent or truncated. The workflow uploads the complete `artifacts/` directory, containing the JSON manifest and the three GRIB2 files. The raw files are CI evidence only; they are not committed to the repository or persisted to the production database. Artifact retention is controlled by the workflow (30 days for scheduled probes).

The first successful probe artifact (ID `16888217992`) predates this archival correction and contains only its JSON manifest. It must not be cited as containing raw GRIB2. A later successful artifact from the corrected workflow is required to verify raw-file retention.
