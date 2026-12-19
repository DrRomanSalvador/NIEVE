# Production evidence ledger — 19 December 2026

**Repository:** `aramonnieve/NIEVE`  
**Main commit deployed:** `835196dd8d329a4553c5d7ca74650b5af6e8c8fb`  
**Railway deployment:** `c8983895-68af-4b42-ace8-95fa85cd272d` — `SUCCESS`  
**Public service:** https://nieve-production.up.railway.app  
**Scope:** read-only verification. No production data was modified by these checks.

## 1. Runtime and delivery evidence

- Railway deployment `c8983895` completed successfully for commit `835196dd`.
- GitHub `fast-ci`: SUCCESS (run 50546159987).
- GitHub `free-execution-policy`: SUCCESS (run 50546160015).
- Test, PostgreSQL integration, PostGIS schema integration and API image build completed without failed steps.

A successful deployment proves that the image starts. It does not prove that every external source is available.

## 2. AEMET official hourly observations — verified

The HTML scraper has been replaced by the official AEMET OpenData conventional-observation endpoint.

Railway verifier results on deployment `c8983895`:
- `aemet-hourly-observations-formigal-panticosa`: VERIFIED.
- `aemet-hourly-observations-freshness`: VERIFIED; both station timestamps are valid and no older than 12 hours.
- Official station IDs `9445L` and `9451F` were independently matched to the AEMET station inventory.

This establishes that the service is receiving recent hourly point observations for both stations. It does not make those observations piste-level or a snow-depth measurement.

## 3. Forecast and model evidence

### ECMWF persistence

The last completed production persistence verifier reports:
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

## 4. Other source status

| Source/product | Observed state | What the evidence establishes |
|---|---|---|
| AEMET mountain forecast | `ONLINE` | Official mountain forecast endpoint retrieved successfully |
| AEMET mountain bulletin | `ONLINE` | Bulletin endpoint retrieved successfully |
| AEMET station observations | `AVAILABLE` | Official hourly API now returns recent observations for both stations |
| AEMET daily history | `UNAVAILABLE` in the previous production pilot snapshot | No separate daily-history persistence proven |
| AEMET official alerts | HTTP 200 on deployment `c8983895` | Current public endpoint responds successfully (934 ms) |
| AEMET BPA | `ONLINE` | Raw JSON retrieved; structured extraction is not yet mapped to a validated schema |
| SAIH telenivometers | `PARTIAL` | Context layer exists; no complete live observation series established |
| ERHIN | `AVAILABLE` | Historical context is available; not a current field observation |
| CNIG MDT05 | `UNAVAILABLE` | Product resolver/download not operational |
| Sentinel-1/2 | Catalogue discovery | Discovery does not prove a downloaded, processed and persisted raster |
| ECMWF NWP | `ready` persistence | Values are stored; not assimilated into the snowpack model |
| CLMS SCE/GFSC | `FAILED` on current deployment | 0 verified assets; no successful acquisition; checksums not validated |

The unified fusion route includes explicit evidence layers for AEMET observations/inventory, SAIH, ERHIN, CNIG MDT05, Sentinel-2 processed snow cover and persisted independent source evidence. A layer being present in the response proves integration into the evidence contract, not that the source currently supplies usable values.

## 5. CLMS raster blocker — verification still open

The production service previously reported:
- Scheduler enabled: `true`.
- Copernicus EODATA credentials configured: `true`.
- Persistent storage mount verified: `true`.
- Latest catalogue acquisition date: `2026-10-02`.
- Assets written or verified: `0`.
- Last successful acquisition: none.

The first raster-read failure was `ImportError: libexpat.so.1: cannot open shared object file`. Main commit `fc2d5f4` installed Debian `libexpat1` and added a Docker build-time Rasterio check; the image build and deployment succeeded. The post-fix checks on that deployment still failed (one reported `EnvError`, another retained the Expat import error). The verifier on deployment `c8983895` is now **FAILED**. It reports `status=UNAVAILABLE`, `last_success_at=null`, `all_asset_checksums_match=false`, and `assets_written_or_verified=0`. This is a second post-fix failure. The first failure after the Expat change also showed the missing `libexpat.so.1` import error. Per the verification rule, no further blind redeploy was attempted; inspect the actual runtime image/library loading path before changing production again.

**No claim of operational CLMS raster ingestion is made until the current verifier reports at least one persisted asset with matching checksum.** No further fix is claimed in this evidence snapshot.

## 6. Scientific validation boundary

The annual ERHIN baseline workflow completes temporal rolling-origin, spatial leave-one-station-out and combined spatiotemporal holdout calculations. It is an annual snowfall-accumulation baseline, not validation of an advance snowpack forecast.

No MAE/RMSE/CRPS/Brier/F1 metric from this baseline should be presented as the accuracy of the operational snow prediction engine.

## 7. Commercial and transfer limits

Not established:
- Validated predictive skill against independent, time-aligned snow observations.
- Operational CLMS raster persistence.
- Complete live SAIH observations with confirmed access and redistribution rights.
- Downloaded and processed CNIG MDT05 coverage.
- A commercial hourly forecast provider.
- Customer contracts, paid pilots, recurring revenue or buyer offers.
- A signed IP/third-party data rights schedule and a verified commercial ZIP/SBOM/clean install.

## 8. Evidence links

- Main commit: https://github.com/aramonnieve/NIEVE/commit/835196dd8d329a4553c5d7ca74650b5af6e8c8fb
- Main fast CI: https://github.com/aramonnieve/NIEVE/actions/runs/50546159987
- Main free-execution policy: https://github.com/aramonnieve/NIEVE/actions/runs/50546160015
- PR #219 (live source fusion): https://github.com/aramonnieve/NIEVE/pull/219
- PR #220 (partial fusion response): https://github.com/aramonnieve/NIEVE/pull/220

**Interpretation:** NIEVE has a deployed, source-aware evidence-fusion API, recent AEMET station observations and persistent ECMWF data. It does not yet have a validated commercial snow forecast.
