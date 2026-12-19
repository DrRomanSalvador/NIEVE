# RT-INTEGRATE — evidence and blockers

Date: 2026-12-19  
Base: `main` at `0d2fcbb0baff0d2c3dddb80ad0915116752b95f5`  
Working branch: `rt-integrate-20261219`

## Current verified platform state

- Railway service `NIEVE` in `tranquil-wholeness / production`: deployment `1d05f65a-fbb7-486c-9036-569031a5c5b9` reached `SUCCESS` for commit `0d2fcbb0baff0d2c3dddb80ad0915116752b95f5`.
- One NIEVE replica is running; PostgreSQL and the backup service were also `SUCCESS`.
- Root directory is empty (repository root), and Dockerfile path is `backend/Dockerfile`.
- Railway billing at the time checked: current bill USD 0.00, projected bill USD 0.00, projected usage USD 0.36, credits balance USD 4.36. List-price usage is not zero; no further deployment was run while the zero-usage condition remains unmet.
- GitHub Actions run [50528031441](https://github.com/aramonnieve/NIEVE/actions/runs/50528031441) completed SUCCESS: registry contract, production read-only HTTP smoke and annual baseline jobs all passed.
- Read-only production HTTP results (run 50528430706): `/api/health` returned `status=ok`, `build_sha=0d2fcbb0baff0d2c3dddb80ad0915116752b95f5`, `pilot_commercial_mode=true`, `ingestion_scheduler_enabled=true`, and `pistes_seeded=101` (Formigal only).
- `/api/pilot/live-aramon` returned both `formigal` and `panticosa`, with overall status `PARTIAL_SOURCE_GATED`.
- `/api/ingestion/status` reported a 10,800-second (3-hour) weather cycle and 172,800-second (48-hour) satellite discovery cycle, not the requested 6-hour forecast cadence. `ECMWF_OPEN_DATA_ENABLED=false`; NWP tables are ready and contain 30 runs / 2,340 values, latest initialisation 2026-12-19 06:00 UTC and latest valid time 2026-12-24 06:00 UTC. These stored rows do not prove the ECMWF acquisition scheduler is currently enabled.
- At the same check, AEMET mountain forecast and mountain bulletin were `ONLINE` in the durable store, but AEMET station observations and daily history were `UNAVAILABLE`; Formigal and Panticosa current-weather fields were `NOT_AVAILABLE`/null. AEMET's keyed API path was `UNCONFIGURED_API_KEY`; SAIH was `UNCONFIGURED`; Open-Meteo was disabled as required. Sentinel-1 and Sentinel-2 had recent catalogue metadata, but the detail explicitly said `discovery_only=true; raster_download=false`; these are not LIVE data ingestions. CLMS SCE raster status was `AUTH_REQUIRED`, scheduler disabled, credentials absent, no last-success record and no asset checksums.
- The smoke workflow was read-only; it did not mutate production PostgreSQL.

## Independent historical dataset

The repository contains `data/erhin_published_annual_accumulation_2008_2013.json`:
- 10 ERHIN telenivometer stations × 6 hydrological years (2008–2013): 60 station-year annual snowfall-accumulation values.
- These are published independent ground-network aggregates, not raw hourly/daily series.
- They are annual snowfall accumulation (cm), not snow depth (cm), SWE (mm), or ski-piste measurements.
- The publication reports some gap filling by its authors; it is not an untouched raw sensor dataset.
- The existing `scripts/backtest_erhin_annual_accumulation_baseline.py` computes temporal, spatial and combined out-of-sample baseline metrics. This can support a baseline benchmark only, not validation of NIEVE's operational forecast, snow-depth evolution, SWE, melt or ROS.
- `data/erhin_field_campaign_2013_2014.json` contains two dated field campaigns with unresolved transcription/name conflicts and provisional review status. It is not a sufficient temporal validation set.
- SAIH summary statistics are not raw timestamped series and are explicitly ineligible for run-level backtesting.

The baseline run completed on GitHub Actions run 50528031441 and produced artifact `nieve-independent-annual-baseline` (artifact ID `17325198514`, SHA-256 `35c10e21681157fe721c4c62ea82a63e987c2bdcd777abf334326cc32f7b6890`). Its measured metrics are:
- Temporal rolling-origin baseline: n=20, MAE 185.083 cm, RMSE 215.731 cm, bias −185.083 cm.
- Spatial leave-one-station-out interpolation: n=60, MAE 184.393 cm, RMSE 220.844 cm, bias +6.486 cm. This uses same-year observations at neighbouring stations and is not an advance forecast.
- Combined spatiotemporal holdout: n=20, MAE 222.050 cm, RMSE 276.796 cm, bias −176.465 cm.
No forecast-skill metric is to be described as validated unless independent, time-aligned observations are paired with archived forecast initialisation/lead times and pass the independent temporal holdout.

## Current ingestion architecture gaps found in source

- Production `backend/app/ingestion_scheduler.py` is still the deployed code: it defines only Formigal coordinates, a 3-hour weather cycle and a 48-hour satellite cycle. This working branch changes its schedule to hourly AEMET station observations, a 6-hour ingestion cycle and daily satellite discovery; this has not been deployed.
- `backend/app/continuous_ingestion.py` likewise defines only Formigal in its resort map. Its current cycle calls AEMET station observations for both IDs, AEMET mountain bulletin/forecast and daily history, SAIH, ECMWF, CHE ERHIN and IceAragon adapters; several of those are explicitly gated or have not demonstrated durable persistence.
- The official ECMWF ingestion path records IFS, AIFS Single and IFS Ensemble; the current evidence does not establish AIFS ENS, NOAA GFS or a 15-day six-hourly AIFS ENS product in the production store.
- CLMS/Sentinel discovery and probe code is not equivalent to a persisted, QA-checked raster ingestion. Satellite revisits are not continuous hourly observations.
- SAIH is kept `BLOCKED` until public access, product-level terms and station feed persistence are demonstrated.
- Aramón reports, piste states, lifts and webcams remain link-only in this source register. This does not block the rest of the MVP; it only prevents claiming or ingesting those operator-specific data as product observations.

## API surface found

The existing app exposes `/api/health`, `/api/ingestion/status`, `/api/pilot/live-aramon`, `/api/observations/snow/latest`, `/api/sources`, and satellite catalogue endpoints. The requested generic `/api/forecast?station=...`, `/api/observations?station=...`, `/api/satellite?station=...`, and `/api/sources/status` contracts were not found in the current route declarations. Do not claim those exact contracts exist.

## Registry state

The normalized registry now has 38 sources. Current states are:
- DEGRADED: 10 — adapters/catalogue or public data exist, but durable live persistence, QA or latency is not verified.
- BLOCKED: 28 — source-specific access, product licence, credentials or integration gate remains unresolved.
- LIVE: 0 — no source is promoted without durable persistence evidence.

Latency is explicitly `NOT_MEASURED` where no measurement exists. Units remain product-specific where the provider has multiple variables.

## Commercial release

- `COMMERCIAL_BUILD_PROOF.md` still says no commercial ZIP has been generated or inspected.
- `SBOM_STATUS.md` still says the existing SBOM is partial and not transitively complete.
- The current repository-wide code and frontend contain legacy Open-Meteo references. A zero-match commercial ZIP cannot be honestly claimed from the full source tree without a tested, dependency-complete allowlist and a working commercial runtime entrypoint.
- The current `scripts/package.sh` packages a separate CSV-audit product, not the NIEVE MVP; it must not be used as the NIEVE release builder.
- No ZIP, SHA-256, full CycloneDX SBOM or archive grep result is claimed here.

## Execution status

This branch enables a non-empty MVP workflow, adds hourly AEMET observation scheduling and six-hour ingestion cadence in code, and computes the published annual-accumulation baseline. The production smoke test passes but demonstrates that the live feeds are still incomplete. Live source probes, dependency-complete commercial packaging and complete SBOM generation remain separate gates. Production PostgreSQL was not modified; no new Railway resources were created.
