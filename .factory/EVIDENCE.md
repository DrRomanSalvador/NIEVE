# CSV Audit — evidence status

## Previous verified build
- Workflow run: 50497312606 (SUCCESS)
- Commit: 7f4bebf9ff7cef7216a5f1c891ae163cb5b71c9d
- Unit tests: 10/10 PASS
- Playwright E2E: 5/5 PASS
- This run's ZIP did not yet include the seller NIF.

## Current legal-document update
- Seller name, NIF, postal address and contact email are included in customer documents with the owner's express authorization.
- Packaging asserts that all legal documents are present, that the legal status remains NOT AUTHORIZED FOR COMMERCIALIZATION, that the contact email is included, and that the NIF is present in TERMS.md, SALES.md and LEGAL_STATUS.md.
- This commit must be validated by GitHub Actions before any new ZIP hash or artifact is certified.
- Commercial gate remains NOT AUTHORIZED: tax registration/status, VAT and invoicing, compliant order/confirmation flow, express consent for immediate digital supply and independent legal/tax review remain unresolved.


## Multi-source commercial gate — 2026-12-19
- Branch: feat/multisource-free-main-20261219
- Status: BLOQUEADO / NOT CERTIFIED FOR COMMERCIAL RELEASE.
- Added SOURCES.md with source-specific licensing classifications and primary evidence URLs.
- Added backend/app/weather_provider.py: provider contract and priority fallback resolver.
- Added backend/app/weather_provider_adapters.py: AEMET, CLMS, ERHIN, CHE-SAIH, Aramón link-only, Open-Meteo paid and blocked-free adapters.
- Added backend/tests/test_weather_provider.py: fallback, commercial filtering and no-data tests; not executed in this session.
- Legal findings: CLMS terms expressly permit commercial use with attribution; ERA5-Land and CERRA-Land CDS entries show CC-BY 4.0; Open-Meteo Free API terms restrict service use to non-commercial; AEMET has free Annex-II and priced Annex-I products, retains IP/logo and channel-specific legal notices.
- Not integrated: production forecast path remains in backend/app/weather.py and still makes direct Open-Meteo calls.
- Not integrated: no ERA5-Land/CERRA ingestion adapter; no CLMS raster download/processing; no dataset-level commercial permission for legacy ERHIN, CHE-SAIH or Aramón.
- No evidence: tests, live fallback probe, health check, UI freshness, screenshots, PDF report, alert deduplication or commercial artifact.
- Production/Railway untouched; no secrets/variables changed; no Actions run; spend €0.00.

See docs/MULTISOURCE_COMMERCIAL_GATE.md.

- Added a fail-closed guard in backend/app/weather.py: mode=public now raises when COMMERCIAL_BUILD=true; test added in backend/tests/test_commercial_weather_gate.py. This gate has not been executed.
- The deployment/build pipeline does not yet enforce COMMERCIAL_BUILD=true, and the provider resolver is not wired into the forecast/simulation path. Do not treat this as proof that any existing deployment or artifact is commercially clean.


## MULTISOURCE-FINISH audit — 2026-12-19 (repository/API inspection; no CI run)
- Audited branch: `feat/multisource-free-main-20261219`; observed tree commit: `c53cec541df4d3677bd12ba3865eacce5f7f7a76`. The user-specified ref `feature/multisource-free-20261219` was not verified; the existing branch is named `feat/multisource-free-main-20261219`.
- STATUS: BLOCKED. This is an evidence update, not a completion certificate.
- Real prediction path: `backend/app/main.py::_weather_uncached` calls `forecast_bundle` from `backend/app/weather.py`; that module still contains direct HTTP Open-Meteo Free and paid endpoint logic. `WeatherProvider` / `FallbackResolver` are not imported or called by the prediction path. Commercial mode currently rejects mode=public at the route, but this is not physical exclusion from a distributable.
- Resort coverage: `RESORTS` currently contains only Formigal; `/api/metadata` explicitly declares Panticosa excluded. No Panticosa endpoint/dashboard proof is available.
- AEMET: an existing mountain bulletin adapter reports 24-hour fresh-snow accumulation only, not the requested five-variable forecast schema. Separate station-observation and regional daily forecast parsers exist, but they are not normalized through WeatherProvider; no real fixture bundle/parser test was executed here. AEMET current WeatherProvider adapter is therefore partial/conditional, not a full normalized provider.
- ECMWF: `backend/app/ecmwf_open_data.py` downloads/decodes ECMWF forecast products and preserves cycle/model/parameter/lead-time metadata; its module docstring explicitly states data are not fed into the production snow engine. No WeatherProvider adapter or prediction-path integration was verified. ECMWF remains forecast data, never an observation.
- Commercial package: no commercial ZIP was generated. No grep over a ZIP was performed. The backend Dockerfile copies `backend/app` wholesale, so the existing Open-Meteo free call path remains present in the backend image source tree. No physical exclusion proof exists; no paid key/endpoint was inspected or packaged.
- CI: GitHub Actions allowance/minute balance was not available through the connected GitHub API. No runner was started; CI status is NOT RUN, not PASS or BLOCKED due to quota exhaustion.
- Source operational status: AEMET = CONDITIONAL (existing source parsers/adapters, incomplete variable normalization and wiring); ECMWF = CONDITIONAL (real forecast ingestion module, not connected to production predictor); ERA5-Land = BLOCKED (no normalized ingestion adapter verified); CERRA = BLOCKED (no normalized ingestion adapter verified); CLMS = BLOCKED for operational snow values (catalogue adapter only; no verified raster values in predictor); ERHIN = BLOCKED (dataset-specific commercial reuse unresolved); CHE-SAIH = BLOCKED (commercial reuse unresolved); Aramón = BLOCKED for integration (official link only; no licensed feed).
- Product gates not verified: provenance in prediction endpoint, freshness/source per variable, visible fallback, CSV/PDF provenance export, alert gating, Formigal/Panticosa screenshots, and a commercial ZIP scan.
- No PR opened, no merge, no main-branch change, no Railway/production changes, no secrets/variables changed, no Actions minutes consumed; spend attributable to this audit: €0.00.


## AEMET OpenData live integration — 2026-12-19 (code committed; runtime not yet verified)
- Branch: `feat/multisource-free-main-20261219`; commit: `f885653716fd1b2b56a5d5788b047cbe708662e3`.
- Added `backend/app/aemet_live.py`: free OpenData API client for conventional station observations, municipal daily/hourly forecasts, and official nivological forecasts. Uses only `AEMET_OPEN_DATA_API_KEY`; no paid AEMET or Open-Meteo subscription.
- Added read-only routes: `/api/v1/observations/aemet/live`, `/api/v1/forecasts/aemet/municipal`, `/api/v1/forecasts/aemet/nivological`.
- Added AEMET adapter methods for current observations, municipal forecast and nivological forecast; all preserve native product semantics and source attribution. Added tests for normalization, null/trace handling and parameter validation.
- Station observation normalization preserves original payload, station ID, timestamp, coordinates, elevation, temperature, precipitation, wind, humidity and pressure when supplied. Unavailable or trace values remain null; no zero imputation.
- API metadata and payload decoding explicitly uses ISO-8859-15, as documented by AEMET OpenData.
- Critical boundary: these products are not yet wired into `main.py::_weather_uncached` or the 336-hour simulation forcing. AEMET station observations are not forecasts; municipal/nivological products are returned in native structures and are not fabricated into hourly numeric rows.
- API key value was not read, created or changed. Live API probe not run. Tests not executed.
- Latest branch head: `f885653716fd1b2b56a5d5788b047cbe708662e3`; 14 commits ahead of main, 0 behind. No PR, merge, main change or Railway deployment.
- GitHub Actions reported one push run for `mvp.yml` with 0 jobs and conclusion failure; no test job ran and no test result is certified. No manual workflow was launched. No spend attributable to this code work: €0.00.
- AEMET integration status: CODE IMPLEMENTED / RUNTIME AND TESTS UNVERIFIED / PREDICTION ENGINE NOT INTEGRATED.


## PREDICTOR-REAL execution audit — 2026-12-19
- STATUS: BLOQUEADO; no merge/deploy.
- Branch compared against main: 15 commits ahead, 0 behind. Main SHA: 280ce77601d9e4aaab37ad70ed7f040da4445abc.
- Railway service configuration verified read-only: source branch is `main`; therefore its GitHub autodeploy is scoped to main, not this feature branch. Live deployment unchanged; staged Railway patch exists but was not applied.
- Actual prediction path remains `main.py::_weather_uncached -> weather.forecast_bundle`; `WeatherProvider` is not wired into it.
- AIFS: existing `ecmwf_open_data.py` has AIFS model metadata, but deterministic steps are currently declared only through 120 h; no 60-step/360 h adapter or predictor integration verified.
- AEMET: API client exists, but key is absent from Railway variable names. Observation timestamps remain source-native strings; no STALE >2 h logic, no 9445L/9451F station contract verified. No AEMET live call performed.
- Resort routing remains `RESORTS={formigal: ...}`; Panticosa absent.
- CLMS adapter returns catalogue metadata, not verified snow-cover raster values. ERA5-Land/CERRA adapters not present in the provider implementation inspected.
- Tests: fixture parser tests exist for partial AEMET normalization only. No AIFS parser, 60-step, STALE, dual-station endpoint, or full commercial package exclusion tests verified. No tests/CI run; no pass claim.
- Commercial exclusion: Dockerfile copies `backend/app` wholesale and `weather.py` retains Open-Meteo Free code path. Guard alone is not physical exclusion proof.
- GitHub PR workflow contains Postgres/PostGIS and browser E2E jobs. Since Actions quota could not be verified, no runner was started. No screenshots/artifacts generated.
- OWNER_ACTION.md created with the missing AEMET key step and the remaining technical gates.
- No PR, merge, main change, production deployment, Railway variable/secret change. Spend: €0.00.


## PREDICTOR-REAL incremental implementation — 2026-12-19
- Latest implementation branch: `feat/multisource-free-main-20261219`; parent main remains unchanged.
- Added standalone `fetch_aifs_single` to `backend/app/ecmwf_open_data.py`. It requests one AIFS Single product, six parameters (2t, tp, sf, ssrd, 10u, 10v), and exact leads 6, 12, ..., 360 h. It rejects missing/extra parameter-lead fields and checks valid_time against the model cycle and lead.
- Added `backend/app/aifs_series.py`: normalizes Kelvin to °C, precipitation and snowfall water-equivalent metres to mm, accumulated radiation J/m² to MJ/m², wind components m/s, and derives wind speed from the paired 10u/10v values. Output contains source, variable, unit, data_type=FORECAST, valid_time, lead_time_hours, step bounds, quality and nearest-grid metadata. No hourly interpolation and no zero filling. Expected normalized output: 420 rows (7 variables x 60 valid times), conditional on a complete real AIFS response.
- Added `AifsOpenDataAdapter` to the WeatherProvider adapter layer. It calls the standalone AIFS product fetch, not the combined IFS/ensemble bundle.
- Added `backend/app/predictor_api.py` and mounted its router in main. New read-only contract: `/api/forecast?station=formigal` and `/api/forecast?station=panticosa`. Station references: Formigal AEMET 9445L / municipality 22204; Panticosa Petrosos AEMET 9451F / municipality 22170. AIFS forecast rows and AEMET observation rows are separate; municipal hourly forecast remains explicitly SOURCE_NATIVE_UNNORMALIZED.
- Added AEMET observation freshness classification: timezone-aware source timestamps are normalized to UTC; age >2 h is STALE; timezone-naive timestamps remain TIMEZONE_OR_TIMESTAMP_UNKNOWN and are not assumed UTC.
- Added fixtures/tests: `test_aifs_series.py` (60 leads, unit normalization, missing leads, wind derivation), `test_aemet_freshness.py`, and `test_predictor_api.py`; updated `test_ecmwf_open_data.py` to expect 60 AIFS steps and test standalone retrieval.
- IMPORTANT: none of these tests have been executed in this session. No GitHub Actions runner was started because private-repository quota could not be verified. No CI pass is claimed.
- IMPORTANT: this new endpoint is a source-separated meteorological feed; it is NOT yet wired into the existing physical snow simulation path `main.py::_weather_uncached -> weather.forecast_bundle -> simulate`. The current engine's 336-hour hourly input contract is incompatible with raw 6-hour AIFS steps without a deliberate model redesign. Do not relabel or interpolate.
- AEMET municipal hourly payload is retained in native format and marked unnormalized; parser-to-row normalization is still pending. AEMET key is not configured in Railway, so live AEMET observation/forecast status will be NO_DISPONIBLE until the owner adds it.
- CLMS remains NO_DISPONIBLE for these station pixels because station/resort coverage is not yet verified by the endpoint. ERA5-Land/CERRA historical ingestion adapters remain absent. UI charts, CSV/PDF provenance export, screenshots, and physical commercial exclusion of Open-Meteo Free remain incomplete.
- No merge, PR, main update, Railway variable change, deployment, or spend. Cost: €0.00.


## PREDICTOR-REAL final branch audit — 2026-12-19
- Final branch HEAD: `9009af40d93170a97f89dcff9b5ae665bbc0ffee`; compare with main: 39 commits ahead, 0 behind; main SHA remains `280ce77601d9e4aaab37ad70ed7f040da4445abc`. Branch tree has 424 entries and all new predictor modules/tests are present.
- Implemented AIFS fetcher is now standalone: one AIFS Single product, 6 parameters x 60 leads (360 source fields), valid-time checks, and 420 normalized rows after derived wind speed. This is code-level contract only; no live AIFS response was fetched in this audit.
- Added WeatherProvider AIFS adapter and mounted `/api/forecast?station=formigal|panticosa`. Endpoint separates AIFS forecast, AEMET station observations, and AEMET municipal hourly forecast; CLMS and ERA5/CERRA explicitly return unavailable with reasons until their values/adapters are integrated.
- Station mappings in code: Formigal/Sarrios 9445L, municipality 22204; Panticosa/Petrosos 9451F, municipality 22170. AEMET municipal hourly payload is labelled SOURCE_NATIVE_UNNORMALIZED; it is not represented as fully normalized variable rows.
- AEMET freshness: >2 h is STALE only when a timezone-aware source timestamp proves it; naive timestamps remain TIMEZONE_OR_TIMESTAMP_UNKNOWN.
- Test files present: `test_aifs_series.py`, `test_aemet_freshness.py`, `test_predictor_api.py`, and updated `test_ecmwf_open_data.py`. No tests were run. Combined commit status returned no statuses. The only push workflow run observed was `mvp.yml` with 0 jobs and conclusion failure; no test job ran. No PR exists and no pull_request workflow run exists.
- Railway remains on source branch `main`; no Railway variables/secrets changed. `AEMET_OPEN_DATA_API_KEY` is absent from service variable names. No deploy occurred.
- Critical remaining gate: source-separated weather endpoint is not wired into the physical snow simulation engine; engine input remains hourly while AIFS is 6-hourly. No interpolation has been added. CLMS station pixel coverage, ERA5/CERRA historical adapters, normalized AEMET municipal rows, commercial physical exclusion of Open-Meteo Free, UI, CSV/PDF, and screenshots remain unverified/incomplete.
- STATUS remains BLOCKED; no merge/PR/deploy. Cost: €0.00.
