# Production evidence ledger — 19 December 2026

**Repository:** `aramonnieve/NIEVE`  
**Main commit deployed:** `fc2d5f4bd2e090f64f6c258de24fcb76187dbc03`  
**Railway deployment:** `b497258a-4b7b-4413-986a-e1ab72f8a773` — `SUCCESS`  
**Public service:** https://nieve-production.up.railway.app  
**Scope:** read-only verification. No production data was modified by these checks.

## 1. Runtime and delivery evidence

- Railway health verifier matched the exact deployed `build_sha` to `fc2d5f4bd2e090f64f6c258de24fcb76187dbc03`.
- `/api/health`: HTTP 200; exact build SHA verified.
- `/ready`: HTTP 200 on the preceding production verification.
- GitHub `fast-ci`: SUCCESS on commit `fc2d5f4` (run 50545758852).
- GitHub `free-execution-policy`: SUCCESS on commit `fc2d5f4` (run 50545758884).
- The deployment completed successfully. A successful deployment is not proof that every source adapter is operational.

## 2. Forecast and model evidence

### ECMWF persistence

The production ingestion status and Railway verifier report:
- NWP persistence status: `ready`.
- Database tables: present.
- Stored runs: 33.
- Stored values: 2,574.
- Latest run issued: `2026-12-19T12:00:00Z`.
- Latest valid time: `2026-12-24T12:00:00Z`.

A separate source summary reports three current runs and 234 values across IFS, AIFS single-run and IFS ensemble products. These are different summary scopes and must not be added together.

**Scientific boundary:** persisted NWP values are available as evidence, but are not yet assimilated into the numerical snowpack model. Persistence is not forecast validation.

### Current prediction availability

- `PILOT_COMMERCIAL_MODE=true`.
- `commercial_forecast_configured=false`.
- Open-Meteo Free and Customer API are excluded from the commercial pilot.
- Formigal and Panticosa weather status: `NOT_AVAILABLE`.
- 24-hour snowfall status: `NOT_AVAILABLE`.
- The unified fusion API preserves evidence and declares prediction unavailable when no approved hourly provider exists.

The API being available is not equivalent to a live snow forecast being available.

## 3. Source status — production read-only evidence

| Source/product | Observed state | What the evidence establishes |
|---|---|---|
| AEMET mountain forecast | `ONLINE` | Official mountain forecast endpoint retrieved successfully |
| AEMET mountain bulletin | `ONLINE` | Bulletin endpoint retrieved successfully |
| AEMET station inventory | `AVAILABLE` | Official inventory contains station IDs 9445L and 9451F |
| AEMET station observations | `UNAVAILABLE` | The old HTML endpoint returns HTTP 200 but contains no `<tr>` rows; the parser therefore returns `NO_VALUES_REPORTED` |
| AEMET official alerts | HTTP 200 | CAP feed responds with the expected contract |
| AEMET BPA | `ONLINE` | Raw JSON retrieved; structured extraction is not yet mapped to a validated schema |
| SAIH telenivometers | `PARTIAL` | Context layer exists; no complete live observation series established |
| ERHIN | `AVAILABLE` | Historical context is available; not a current field observation |
| CNIG MDT05 | `UNAVAILABLE` | Product resolver/download not operational |
| Sentinel-1/2 | Catalogue discovery | Discovery does not prove a downloaded, processed and persisted raster |
| ECMWF NWP | `ready` persistence | Values are stored; not assimilated into the snowpack model |
| CLMS SCE/GFSC | `UNAVAILABLE` | No verified raster assets or checksums |

The unified fusion route includes explicit evidence layers for AEMET observations/inventory, SAIH, ERHIN, CNIG MDT05, Sentinel-2 processed snow cover and persisted independent source evidence. A layer being present in the response proves integration into the evidence contract, not that the source currently supplies usable values.

## 4. CLMS raster blocker — fix deployed, runtime failure persists

The production service reports:
- Scheduler enabled: `true`.
- Copernicus EODATA credentials configured: `true`.
- Persistent storage mount verified: `true`.
- Latest catalogue acquisition date: `2026-10-02`.
- Dates attempted: `2026-10-02`, `2026-10-01`, `2026-09-30`.
- Assets written or verified: `0`.
- Last successful acquisition: none.
- Checksums: not verified.

The original error was `ImportError: libexpat.so.1: cannot open shared object file`. Main commit `fc2d5f4` installed Debian `libexpat1` and added a Docker build-time check using `ctypes.CDLL('libexpat.so.1')` and Rasterio's environment context. The image build and Railway deployment succeeded.

**However, the post-deploy CLMS verifier failed again with the same missing-library error while reading the COG.** Therefore the Docker change has not fixed the production raster-read path. No second deployment attempt has been made. This issue is handed over for human investigation of the actual runtime image/library loading path.

## 5. AEMET hourly observations — parser mismatch

- Official inventory verification confirms that `9445L` and `9451F` are valid station IDs.
- The current scraper requests AEMET's HTML hourly page. The response is HTTP 200 and about 162 KB, but contains zero `<tr>` table rows.
- The existing parser depends on those rows, so both stations are returned as `NO_VALUES_REPORTED`.
- A read-only probe of the official OpenData conventional-observation API has been created and is waiting for confirmation to use the service variable `AEMET_OPEN_DATA_API_KEY`. No key value is exposed to the assistant.

This is not evidence that the two stations are invalid; the official inventory match passed.

## 6. Scientific validation boundary

The annual ERHIN baseline workflow completes temporal rolling-origin, spatial leave-one-station-out and combined spatiotemporal holdout calculations. It is an annual snowfall-accumulation baseline, not validation of an advance snowpack forecast.

No MAE/RMSE/CRPS/Brier/F1 metric from this baseline should be presented as the accuracy of the operational snow prediction engine.

## 7. Commercial and transfer limits

Not established:
- Validated predictive skill against independent, time-aligned snow observations.
- Operational CLMS raster persistence.
- Complete live SAIH observations with confirmed access and redistribution rights.
- Downloaded and processed CNIG MDT05 coverage.
- Successful AEMET hourly observation persistence and daily history.
- A commercial hourly forecast provider.
- Customer contracts, paid pilots, recurring revenue or buyer offers.
- A signed IP/third-party data rights schedule and a verified commercial ZIP/SBOM/clean install.

## 8. Evidence links

- Main commit: https://github.com/aramonnieve/NIEVE/commit/fc2d5f4bd2e090f64f6c258de24fcb76187dbc03
- Main fast CI: https://github.com/aramonnieve/NIEVE/actions/runs/50545758852
- Main free-execution policy: https://github.com/aramonnieve/NIEVE/actions/runs/50545758884
- PR #219 (live source fusion): https://github.com/aramonnieve/NIEVE/pull/219
- PR #220 (partial fusion response): https://github.com/aramonnieve/NIEVE/pull/220

**Interpretation:** NIEVE has a deployed, source-aware evidence-fusion API and persistent ECMWF data. It does not yet have a validated commercial snow forecast. The CLMS fix deployed to main has not yet resolved the runtime raster-read error.
