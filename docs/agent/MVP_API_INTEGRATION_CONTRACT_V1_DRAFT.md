# NIEVE MVP — API and Integration Contract v1 (DRAFT)

**Status: APPROVED FOR IMPLEMENTATION — owner instruction “Finaliza”, 2026-12-17.**  
**Contract owner:** Agent A / Integration Architect.  
**Baseline repository:** `DrRomanSalvador/NIEVE`; historical post-PR-140 baseline `37c6e4d166a569867cc36db2e160c0b051ab9079`; PR #148 was opened against `de758e18873f48e677e0edbc30b2739d21cfd23c`.  
**Production URL:** https://nieve-production.up.railway.app  
**Scope:** Formigal and Panticosa; only verified target coordinates, piste geometry and terrain elevations may enter spatially resolved products.

## 0. Baseline discrepancy to resolve before implementation

The owner-provided task says production is at `b90cd6ff`, `DATA_MODE=demo`, the scheduler is off, and the two MVP endpoints return 404. The connected repository evidence currently available instead shows main after PR #140 at merge commit `37c6e4d166a569867cc36db2e160c0b051ab9079`; `backend/app/main.py` already includes `mvp_production_router`, and `backend/app/mvp_production_routes.py` defines the realtime and sector-board routes. The checked-in `docs/agent/STATE.yaml` is stale and still records `30a6d1a`. This discrepancy is **not resolved by source inspection**. Before any deployment/configuration action, Agent G and Agent F must capture the live `/api/health`, `/openapi.json`, deployment SHA, and the requested route responses. No one may assume the user's stated production state or the repository state is the live runtime without this check.

## 1. Endpoint contract

All JSON endpoints return UTF-8 JSON. Successful read responses use `Cache-Control: no-store` for realtime and operational snapshots. All timestamps are RFC 3339 UTC with timezone.

| Method | Path | Success | Other defined responses | Authentication |
|---|---|---:|---|---|
| GET | `/api/health` | 200 | 503 only if readiness contract explicitly fails | Public |
| GET | `/api/realtime/situation` | 200 | 503 if PostgreSQL continuous store cannot be read | Public |
| POST | `/api/realtime/refresh` | 200 | 401 missing/invalid admin token; 503 only for an unhandled persistence/system failure | Bearer `INGESTION_ADMIN_TOKEN` |
| GET | `/api/ops/sector-board?resort=formigal` | 200 | 422 unsupported resort; 503 if required live weather or persistence preconditions fail | Public |
| GET | `/api/predictions/{piste_id}?mode=public` | 200 | 404 unknown piste; 422 invalid mode; 503 live weather/persistence unavailable | Public |
| GET | `/api/ingestion/status` | 200 | 503 only if status backend cannot be read | Public |
| GET | `/openapi.json` | 200 | 404 is a release-blocking defect | Public |

`POST /api/realtime/refresh` is never unauthenticated. A successful authenticated request returns 200 only after the ingestion cycle has completed and the returned situation has been rebuilt from persisted state. The endpoint must not return success merely because a task was queued.

### 1.1 GET /api/realtime/situation — JSON schema

Top-level required keys:
- `situation_at: string(date-time)`
- `overall: SCHEDULER_OFF | ALL_LIVE | PARTIAL | FEED_COLD`
- `scheduler_enabled: boolean`
- `continuous_store_backend: postgresql`
- `counts: { live, degraded, down, missing, disabled, tracked }` (non-negative integers; `tracked` equals the number of source entries)
- `sources: object` keyed by stable source ID
- `client_contract: { poll_seconds_recommended: 30, cache: no-store, meaning: string }`

Each `sources[<source_id>]` object has required keys:
- `class: LIVE | DEGRADED | DOWN | MISSING | DISABLED`
- `status: string | null` (provider-native status)
- `fetched_at: string(date-time) | null`
- `age_seconds: number | null`
- `has_payload: boolean | null`
- `has_last_success: boolean | null`
- `last_success_at: string(date-time) | null`
- `backend: postgresql`

Stable minimum source IDs:
`weather_formigal`, `weather_formigal_full`, `aramon_snow_report`, `saih_telenivometers`, `aemet_mountain_bulletin`, `aemet_avalanche_bulletin_aragon`, `ecmwf_open_data`, `dwd_icon`, `noaa_gfs_gefs`, `meteofrance_arome`, `meteofrance_bra`, `meteocat_peak_forecast`, `clms_fsc_catalogue`, `che_erhin_weekly`, `icearagon_services`, `cnig_dem`.

Classification rules:
- `LIVE`: newest successful fetch within the source-specific freshness TTL and payload passed schema/QC.
- `DEGRADED`: latest attempt failed/staled, but a persisted last-known-good payload exists; return its age and timestamp.
- `DOWN`: configured source has no usable successful payload and the last acquisition failed.
- `MISSING`: expected feed has no persisted state/observation yet.
- `DISABLED`: deliberately disabled by configuration or unavailable due to a documented credential/licence gate.
- No null, zero, placeholder or synthetic observation may be substituted for a missing measurement.

`overall` is derived from these classes and scheduler state; it must never hide a DOWN/MISSING/DISABLED source.

### 1.2 GET /api/ops/sector-board?resort=formigal — JSON schema

Top-level required keys:
- `resort: string`
- `generated_at: string(date-time)`
- `weather_source: string | null`
- `weather_synthetic: boolean | null` — MUST be `false` in production.
- `product_intent: operator_decision_support_screening`
- `calibration_status: UNCALIBRATED_LOCAL | CALIBRATED_OOS`
- `sectors: array<Sector>`
- `independent_observations: { aramon_sectors: array, saih_stations: array }`
- `disclaimer: string`
- `mode: public | open_meteo`
- `model_version: string`
- `forecast_provider: string | null`

Each `Sector`:
- `sector: string`
- `piste_count: integer >= 0`
- `mean_continuity_24h: number | null`
- `mean_median_depth_24h_cm: number | null`
- `min_median_depth_24h_cm: number | null`
- `aramon_sector_observation: object | null`
- `management_flags: string[]`
- `pistes: array<PisteResult>`

Each `PisteResult`:
- `piste_id: string`, `name: string | null`, `difficulty: string | null`
- `h24: HorizonDiagnostics`, `h48: HorizonDiagnostics`
- `initial_swe_status: string | null`

Each `HorizonDiagnostics`:
- `status: OK | MISSING_HORIZON`
- `median_depth_cm: number | null`
- `p10_depth_cm: number | null`
- `p90_depth_cm: number | null`
- `spread_p90_p10_cm: number | null`
- `relative_spread: number | null`
- `physical_continuity_probability: number | null`
- `ensemble_members: integer | null`
- `probability_semantics: empirical_ensemble_frequency_not_calibrated_event_probability`
- `limitations: string[]`

The existing route returns the fields above but currently supplies an empty SAIH list and sets `calibration_status=UNCALIBRATED_LOCAL`. That is an honest degraded state, not acceptance of the final MVP. It must not be relabelled as a validated opening probability. The board may show contextual sector-level Aramón observations but must not present them as per-piste snow depth.

### 1.3 Error body

FastAPI-compatible error object:
`{ "detail": "<stable machine-readable code or safe explanation>" }`.
No traceback, provider token, URL credential, connection string, or raw secret in responses/logs.

## 2. Source and data contract

### Official and specialist sources
- AEMET OpenData: official observations and forecasts; authenticated API via `AEMET_API_KEY`; station IDs/coordinates, timestamps, units, QC and API attribution must be retained.
- AEMET mountain forecast and Aragonese Pyrenees avalanche bulletin: preserve issue time, validity interval, danger region, danger level, avalanche problems, aspect/elevation bands and snowpack narrative. Bulletin is a regional expert assessment, not piste-level measurement.
- SAIH Ebro / MITECO telenivometers: only official, authorized feed or downloaded official historical series; preserve station code, coordinates, instrument, height, units, QC and observation time. No guessed URL.
- ECMWF Open Data: IFS/AIFS deterministic and IFS ENS members; keep model family, stream, product, cycle, member, parameter, level, step/accumulation, native grid, raw SHA-256, attribution and licence. ECMWF members and products are not independent model families.
- DWD ICON Global/ICON-EU: GRIB2 native grid, exact model cycle and forecast lead; use only after target-domain coverage is verified. Do not use ICON-D2 unless its grid demonstrably covers the target.
- NOAA/NCEP GFS and GEFS: preserve deterministic run and ensemble members separately, cycle, lead, grid and checksums.
- Météo-France AROME: authenticated official API; no production fetch until user-provided/authorized token and product rights are configured. Validate the requested grid's coverage at each target coordinate.
- Météo-France BRA: authenticated official avalanche bulletin feed; preserve French massif geography. Never transfer French massif danger values to the Spanish Pyrenees as local values.
- Meteocat mountain/peak forecasts: preserve named peak and explicit elevation bands. Use only in Catalan Pyrenees geographic scope; never treat it as direct Formigal/Panticosa forecast.
- Aramón operator report: preserve piste/lift operational labels separately from sector aggregate snow depth; source issue/fetch times and staleness.
- Open-Meteo: only use the commercial endpoint with an authorized commercial key for commercial production. Free hosted endpoint remains non-commercial only.

### Source state and freshness
Every provider gets independent source state and a source-specific TTL. Acquisition result, parse/QC result and persistence result are separate statuses. A successful HTTP download with zero parsed records is not `LIVE`. A successful parse without durable persistence is not `LIVE` for the persistent-data contract. Last-known-good remains visible as `DEGRADED` and never overwrites provenance.

### Spatial and vertical support
- Canonical resort, station, piste and sensor coordinates must come from verified official metadata or authorized geometry.
- Terrain elevation must be derived from an official DEM (CNIG MDT05/MDT02 or another approved source) with CRS, horizontal/vertical datum, NoData, resolution, tile/version and checksum retained.
- Preserve separately: observed station elevation; model grid-cell elevation/orography; native model pressure/height levels; expert bulletin elevation/aspect bands; DEM-derived piste elevation profile.
- No synthetic piste coordinates, assumed altitude, unvalidated lapse-rate correction, or silent vertical interpolation.
- Each derived/downscaled value carries method/version, source inputs, uncertainty and validation status. A model grid value is not a piste observation.

### Multi-model semantics
Store each provider/model/run/member separately. Align valid time, units, accumulation period, grid and vertical support before comparison. Do not average raw fields or count ensemble members/resolutions of one model family as independent providers. Report coverage and missingness by resort, piste, elevation band, aspect, variable and forecast horizon.

## 3. Environment contract

Required/optional variables are documented without values; no secret values may enter Git.

| Variable | Purpose | Owner |
|---|---|---|
| `DATABASE_URL` | PostgreSQL/PostGIS connection | Agent G; credential never printed |
| `DATA_MODE=public` | Production data mode; synthetic/demo mode forbidden | Agent G |
| `INGESTION_SCHEDULER_ENABLED=true` | Enable scheduled acquisition | Agent G |
| `INGESTION_ADMIN_TOKEN` | Protect manual refresh/run | Agent G; secret |
| `AEMET_API_KEY` | AEMET OpenData | Agent G; secret |
| `SAIH_EBRO_FEED_URL` | Official authorized SAIH endpoint only | Agent G after Agent C validates endpoint |
| `ECMWF_OPEN_DATA_ENABLED=true` | ECMWF acquisition gate | Agent G |
| `ECMWF_OPEN_DATA_SOURCE` | Approved mirror: aws/google/azure/ecmwf | Agent G |
| `OPEN_METEO_API_KEY`, `OPEN_METEO_BASE_URL` | Commercial Open-Meteo endpoint only when licensed | Agent G; secret |
| `METEOFRANCE_API_KEY` | AROME/BRA API access, if approved | Agent G; secret |
| `METEOCAT_API_KEY` | Meteocat API access if required by selected endpoint | Agent G; secret |
| `DWD_ENABLED`, `NOAA_ENABLED` | Explicit provider activation flags | Agent G |
| `PERSISTENCE_AUTO_INIT=false` | Prohibit implicit production DDL | Agent G |
| `ENABLE_GEOPROCESSING_API` | Optional geospatial API; off unless separately approved | Agent G |
| `MONTE_CARLO_MEMBERS` | Existing screening ensemble size | Agent G |

No provider credential may be fabricated, inferred, scraped from a private account, or committed to the repository. If a credential is absent, source state is `DISABLED` or `MISSING`, and the task is blocked for that source only.

## 4. Persistence and migration plan

Agent D alone owns migration authoring, review, backup/restore procedure and application. No other agent edits migration files or performs SQL writes.

1. Existing migration `database/migrations/20261215_001_nwp_forecasts.sql` defines `nwp_forecast_run` and `nwp_forecast_value`; it is pending backup/restore and controlled application. It must be inspected for required fields and idempotency before use.
2. Continuous source snapshots use `continuous_feed_snapshots` with current payload and last-success payload; verify actual migration and constraints before claiming readiness.
3. Observation storage must preserve source, station/sensor ID, variable, observed time, retrieved time, value, units, coordinates, elevation, instrument, QC, licence, raw payload hash and provenance. Proposed normalized table: `environment_observation`; proposed raw archive: `source_payload_archive`.
4. Spatial reference data must preserve canonical resort/piste/station/sensor geometry and DEM-derived elevation profiles, with source/version/hash and CRS/datum. Proposed tables: `mountain_asset`, `mountain_asset_elevation_profile`, `dem_tile_catalog`.
5. Expert avalanche bulletins must be stored independently of NWP and point observations, preserving document hash, publisher, massif/region geometry, issue/validity, danger rating, problems, aspect/elevation bands and attribution. Proposed table: `avalanche_bulletin`.
6. Every migration must be versioned, reversible where practical, idempotent, tested against PostgreSQL/PostGIS integration fixtures, and restore-tested against a private backup before production apply. No migration runs in a request path; `PERSISTENCE_AUTO_INIT=false`.

The proposed table names in items 3–5 are design targets, not existing production objects. Agent D must reconcile them with the current schema and present a migration plan for approval before execution.

## 5. Agent ownership and branch plan

Exactly one accountable agent per mission/file area. No shared editing.

| Agent | Mission | Branch | Forbidden changes |
|---|---|---|---|
| A | Integration architecture, contract, state board, dependencies and merge order | `agent/architecture-contract` | Production application code, migrations, Railway secrets |
| B | FastAPI realtime/ops API and router registration | `agent/backend-realtime` | Migrations, ingestion adapters, Railway |
| C | AEMET, Aragon BPA, SAIH, ECMWF, Open-Meteo, DWD, NOAA, AROME, Meteocat/BRA ingestion and scheduler | `agent/ingestion-real` | Public API contracts, migrations, Railway |
| D | PostgreSQL/PostGIS schema, migration, observation/NWP/bulletin/terrain persistence | `agent/persistence` | API routers, Railway variables |
| E | Frontend status banner and 30-second polling | `agent/frontend-banner` | Backend/API |
| F | Integration, schema, freshness, degraded-state, E2E and HTTP QA | `agent/qa` | Production fixes, migrations, Railway |
| G | Railway backup coordination, environment variables, branch/deploy and runtime verification | `agent/devops` | Application source and migration authoring |
| H | Auth, secret hygiene, CORS, rate limits and security review | `agent/security` | Production code, migrations, Railway config |

One agent per branch, no force push, no history rewrite, no direct main writes, no unilateral merge. A requested cross-area change is a written handoff to the owning agent. Merge order: D → C → B → E → F → G. H reviews security before G deploys. A owns the integration board and resolves contract conflicts.

## 6. Global acceptance gates

- Contract approved before implementation.
- Main SHA, Railway deployed SHA, environment mode and OpenAPI are reconciled by live evidence.
- `/api/health` returns 200 and reports the exact deployed `build_sha`.
- `/api/realtime/situation` returns 200 with the schema in §1.1.
- Authenticated `POST /api/realtime/refresh` returns 200 and its response reflects a newly persisted `last_success_at`; unauthenticated request returns 401.
- `/api/ops/sector-board?resort=formigal` returns 200 with schema in §1.2 and `weather_synthetic=false`.
- `/api/ingestion/status` reports scheduler enabled and each source's configuration/acquisition/parse/persistence status.
- At least one real AEMET or SAIH observation is parsed, QC-checked and durably persisted before claiming an observation feed is operational.
- No `synthetic_demo`, demo source, fabricated observation or synthetic fallback in production prediction or ops output.
- Provider failure yields `DEGRADED`, `DOWN` or `MISSING`; last-known-good is explicitly timestamped and stale.
- `/openapi.json` includes the contracted paths and methods.
- Existing `/api/health` and `/api/predictions/for-001?mode=public` remain healthy.
- All required CI jobs pass on exact PR head; no agent merges to main.
- No secrets in Git, build logs, API responses or public error bodies.
- NWP and observation records preserve cycles, members, variable, units, levels, valid time, spatial support, provenance and raw hashes.
- Every target coordinate/altitude is verified against official station metadata or piste geometry and a validated DEM.
- Forecast skill claims require independent, frozen temporal and spatial out-of-sample validation. Until then `UNCALIBRATED_LOCAL` remains.

## 7. Required HTTP evidence

Run after deployment from an external client and retain timestamp, HTTP status, response body (redacted), response headers, deployment SHA and request ID:
```sh
curl -sS -i https://nieve-production.up.railway.app/api/health
curl -sS -i https://nieve-production.up.railway.app/openapi.json
curl -sS -i https://nieve-production.up.railway.app/api/realtime/situation
curl -sS -i -X POST https://nieve-production.up.railway.app/api/realtime/refresh
curl -sS -i 'https://nieve-production.up.railway.app/api/ops/sector-board?resort=formigal'
curl -sS -i 'https://nieve-production.up.railway.app/api/predictions/for-001?mode=public'
curl -sS -i https://nieve-production.up.railway.app/api/ingestion/status
```
The unauthenticated refresh call above is a security-negative test and is expected to return 401. A separate authorized test uses a secret injected by Railway verifier; never paste the token into chat or Git.

## 8. Blocking inputs and explicit stop conditions

- Agent G must provide a private PostgreSQL backup and successful restore-test evidence before Agent D applies the NWP migration.
- Owner must supply/authorize AEMET, Météo-France and Meteocat credentials where required; absent credentials do not stop public DWD/NOAA/ECMWF/AEMET bulletin work.
- Agent C must verify official SAIH feed endpoints and terms; no endpoint may be guessed.
- Agent D must establish the actual live schema and table migration history before designing or applying new DDL.
- Official piste geometry and DEM product/tile access must be established before piste-level elevation association.
- If the live deployment SHA or environment mode differs from the stated baseline, stop deployment changes and reconcile with Agent A/G.
- If any source returns an unknown schema, missing units, out-of-domain coordinates, invalid time, failed QC or unclear reuse rights, quarantine it and report `MISSING`/ `DEGRADED`; do not infer or silently coerce.

## 9. Approval and execution decision

**Approved by owner instruction “Finaliza” on 2026-12-17.** This approval adopts the response schemas, source IDs/status semantics, persistence design targets (subject to Agent D schema reconciliation), environment-variable names/ownership and global acceptance gates in this document.

Security decision: `POST /api/realtime/refresh` remains protected by Bearer `INGESTION_ADMIN_TOKEN`. Unauthenticated calls MUST return 401; only an authenticated completed refresh that confirms durable persistence may return 200. This is the required secure interpretation of the HTTP acceptance criterion.

Approval does not grant permission to invent or inject credentials, bypass source licences, apply migrations without a verified backup/restore, or deploy without the DevOps owner and project access. Missing provider credentials remain explicit `DISABLED`/`MISSING` states. The owner instruction authorizes implementation planning and code work within the stated ownership boundaries; it does not waive evidence gates.

## 10. Current integration blockers (must be updated with evidence)

- Railway linked accounts available to the current integration session returned no accessible projects; project/environment/service identifiers and deployment access are unavailable. Agent G cannot yet be run.
- The connected tool surface in this session exposes cloud-agent status/transcript operations but no cloud-agent task-launch operation. No independent Railway agents have been started; do not report parallel agent activity.
- Credentials for authenticated AEMET OpenData, Météo-France AROME/BRA and any gated feeds have not been supplied/verified in this session.
- Official piste geometry, validated DEM coverage and a restorable production PostgreSQL backup have not been evidenced here.
- Consequently no migration, Railway variable, scheduler, provider activation or production deployment is authorized/performed by this session.

These are execution blockers, not grounds to fabricate data or weaken acceptance criteria.
