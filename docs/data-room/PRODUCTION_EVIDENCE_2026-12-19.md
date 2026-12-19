# Production evidence ledger — 19 December 2026

**Repository:** `aramonnieve/NIEVE`  
**Main commit deployed:** `f5dc0583694cb7bf975a8a83687312867d4404cd`  
**Railway deployment:** `afc471f0-e5d8-4cd5-b06f-0be2889b1d64` — `SUCCESS`  
**Public service:** https://nieve-production.up.railway.app  
**Scope:** read-only verification. No production data was modified by these checks.

## 1. Runtime and delivery evidence

- Railway health verifier matched the exact deployed `build_sha` to `f5dc0583694cb7bf975a8a83687312867d4404cd`.
- `/api/health`: HTTP 200.
- `/ready`: HTTP 200; PostgreSQL ready.
- `/api/prediction/fusion?resort=formigal`: HTTP 200.
- `/api/prediction/fusion?resort=panticosa`: HTTP 200.
- `/api/v1/alerts/official`: HTTP 200; official AEMET CAP feed contract verified.
- GitHub `fast-ci` for main commit `f5dc058`: SUCCESS.
- GitHub `free-execution-policy` for main commit `f5dc058`: SUCCESS.

These checks prove service availability and API contracts. They do not prove forecast accuracy or uninterrupted third-party source availability.

## 2. Forecast and model evidence

### ECMWF persistence

The production ingestion status reports:

- NWP persistence status: `ready`.
- Database tables: present; no missing tables.
- Stored runs: 33.
- Stored values: 2,574.
- Latest run issued: `2026-12-19T12:00:00Z`.
- Latest valid time: `2026-12-24T12:00:00Z`.

The ECMWF source summary separately reports three current runs and 234 values across IFS, AIFS single-run and IFS ensemble products. These are different summary scopes and must not be added together.

**Scientific boundary:** persisted NWP values are available as evidence, but are not yet assimilated into the numerical snowpack model. Persistence is not forecast validation.

### Current prediction availability

The deployed fusion endpoint returns HTTP 200 and preserves independent evidence when no approved hourly provider is available. The response is explicitly partial; it does not manufacture a prediction.

In the production pilot:
- `PILOT_COMMERCIAL_MODE=true`.
- `commercial_forecast_configured=false`.
- Open-Meteo Free and Customer API are excluded from the commercial pilot.
- Formigal and Panticosa weather status: `NOT_AVAILABLE`.
- 24-hour snowfall status: `NOT_AVAILABLE`.

The API being available is not equivalent to a live snow forecast being available.

## 3. Source status — production read-only smoke test

| Source/product | Observed state | What the evidence establishes |
|---|---|---|
| AEMET mountain forecast | `ONLINE` | Official mountain forecast endpoint retrieved successfully |
| AEMET mountain bulletin | `ONLINE` | Bulletin endpoint retrieved successfully |
| AEMET station observations | `UNAVAILABLE` | No persisted successful observation snapshot |
| AEMET daily history | `UNAVAILABLE` | No persisted successful daily-history snapshot |
| AEMET official alerts | HTTP 200 | CAP feed responds with the expected contract |
| AEMET BPA | `ONLINE` | Raw JSON retrieved; structured extraction is not yet mapped to a validated schema |
| SAIH telenivometers | No live source record in the pilot response | No production live-observation evidence established |
| CNIG MDT | `UNCONFIGURED` | Product resolver/downloader is not configured |
| Sentinel-1 GRD | `ONLINE`, discovery only | Three catalogue items; raster download not enabled |
| Sentinel-2 L2A | `ONLINE`, discovery only in the source registry | Three catalogue items; catalogue discovery alone is not processed snow-cover evidence |
| ECMWF NWP | `ready` persistence | Values are stored; not assimilated into the snowpack model |
| CLMS SCE/GFSC | `UNAVAILABLE` | No verified raster assets or checksums |

The unified fusion route includes explicit evidence layers for AEMET observations/inventory, SAIH, ERHIN, CNIG MDT05, Sentinel-2 processed snow cover and persisted independent source evidence. A layer being present in the response proves integration into the evidence contract, not that the source currently supplies usable values.

## 4. CLMS raster blocker — exact runtime evidence

The latest production status reports:

- Scheduler enabled: `true`.
- Copernicus EODATA credentials configured: `true`.
- Persistent storage mount verified: `true`.
- Latest catalogue acquisition date: `2026-10-02`.
- Dates attempted: `2026-10-02`, `2026-10-01`, `2026-09-30`.
- Assets written or verified: `0`.
- Last successful acquisition: none.
- First raster-read failure: `ImportError`.
- Runtime detail: `libexpat.so.1: cannot open shared object file`.

This is a missing OS-level runtime library in the Docker image, not evidence of an invalid API key. The required correction is to install Debian package `libexpat1` in `backend/Dockerfile` and make the image build execute an import check for `rasterio`. The correction has not yet been applied or deployed.

## 5. Scientific validation boundary

The annual ERHIN baseline workflow completes temporal rolling-origin, spatial leave-one-station-out and combined spatiotemporal holdout calculations. It is explicitly an annual snowfall-accumulation baseline, not validation of an advance snowpack forecast.

No MAE/RMSE/CRPS/Brier/F1 metric from this baseline should be presented as the accuracy of the operational snow prediction engine.

## 6. Commercial and transfer limits

Not established by the evidence above:
- Validated predictive skill against independent, time-aligned snow observations.
- Operational CLMS raster persistence.
- Live SAIH observations with confirmed access and redistribution rights.
- Downloaded and processed CNIG MDT05 coverage.
- Validated AEMET station observation and daily-history persistence.
- A commercial hourly forecast provider.
- Customer contracts, paid pilots, recurring revenue or buyer offers.
- A signed IP/third-party data rights schedule and a verified commercial ZIP/SBOM.

## 7. Evidence links

- Main commit: https://github.com/aramonnieve/NIEVE/commit/f5dc0583694cb7bf975a8a83687312867d4404cd
- Main fast CI: https://github.com/aramonnieve/NIEVE/actions/runs/50544998836
- Main free-execution policy: https://github.com/aramonnieve/NIEVE/actions/runs/50544998861
- PR #220 (partial fusion response): https://github.com/aramonnieve/NIEVE/pull/220
- PR #219 (live source fusion): https://github.com/aramonnieve/NIEVE/pull/219

**Interpretation:** NIEVE now has a deployed, source-aware evidence-fusion API and persistent ECMWF data. It does not yet have a validated commercial snow forecast. The remaining gaps above must be closed before making that claim.
