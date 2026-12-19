# Valuation reassessment — 19 December 2026

**Asset:** NIEVE, repository `aramonnieve/NIEVE`  
**Evidence baseline:** main commit `f5dc0583694cb7bf975a8a83687312867d4404cd`, deployed on Railway.  
**Question:** can the current asset be represented as realistically worth more than €12,500?

## Conclusion

The latest engineering work materially improves the asset: the live service is deployed, the fusion API responds for both resorts, official AEMET alerts respond, ECMWF NWP values are persisted in PostgreSQL, and source evidence is represented in one response contract.

That is a real increase in technical maturity compared with a repository containing only adapters and planned integrations.

**The available evidence still does not justify asserting a current market value above €12,500.** The product currently returns `prediction_status=UNAVAILABLE` when no approved hourly provider is configured. CLMS raster acquisition has zero verified assets because the runtime image lacks `libexpat.so.1`. AEMET station observations and daily history have no successful persisted snapshot. CNIG MDT is unconfigured; live SAIH data is not established. The snowpack model has no independent forecast-skill validation.

A working API and persisted NWP tables are valuable engineering assets; they are not proof of a commercially usable, validated snow forecast.

## What has demonstrably increased value

1. **Deployed software:** exact production build SHA verified against main.
2. **Unified evidence contract:** Formigal and Panticosa endpoints return HTTP 200 and preserve evidence when the forecast provider is unavailable.
3. **Official alert integration:** AEMET CAP endpoint responds successfully.
4. **NWP data asset:** 33 ECMWF runs and 2,574 values persisted, with a latest valid time of 24 December 2026.
5. **Source fusion:** AEMET, SAIH, ERHIN, CNIG and Sentinel-2 evidence layers are represented in the production fusion contract.
6. **Baseline methodology:** annual ERHIN data has temporal and spatial holdout calculations, correctly labelled as baseline rather than forecast validation.
7. **Automated quality controls:** main CI and free-execution policy pass on the deployed commit.

## What prevents a defensible >€12,500 valuation today

| Gate | Current evidence | Valuation consequence |
|---|---|---|
| Live hourly forecast | No approved commercial provider; prediction unavailable | No commercially usable forecast claim |
| CLMS raster | 0 verified assets; missing `libexpat.so.1` | Satellite snow product not operational |
| AEMET station data | Observation and daily-history snapshots unavailable | Local observation layer incomplete |
| SAIH | No production live observation evidence; access terms not established | Cannot value as a live independent data stream |
| CNIG MDT05 | Unconfigured | Terrain-derived elevation/slope layer incomplete |
| Sentinel-2 | Catalogue discovery; processed data availability not established for all resort areas | Do not claim continuous processed snow cover |
| Model validation | Annual accumulation baseline only | No demonstrated predictive advantage |
| Commercial demand | No signed customer contract, payment or buyer offer evidenced | No revenue-based valuation |
| Transfer package | No current verified commercial ZIP/SBOM/clean install acceptance | Transferability not yet proven |

## Correct valuation methods

### 1. Adjusted replacement cost
Calculate verified engineering hours by role and market rate. Discount code that is duplicated, untested, non-transferable or dependent on unavailable rights. Do not equate historical effort with sale price.

### 2. Comparable transactions
Use recent, verifiable sales of similar vertical software with comparable maturity, data rights, recurring revenue and customer concentration. Do not use generic SaaS multiples without comparable evidence.

### 3. Contracted income
Use signed contracts, paid pilots and renewals. A proposed pilot fee is not contracted income and is not an asset valuation.

### 4. Buyer-specific strategic value
Measure a named buyer's cost reduction, risk reduction or incremental revenue and obtain written willingness to pay. Do not assign a strategic premium without buyer evidence.

## Minimum gates before claiming >€12,500

1. Fix the Docker runtime dependency and verify CLMS COG acquisition, persisted assets and checksums.
2. Establish successful AEMET station observations and daily history with timestamps and QC.
3. Obtain and document live SAIH access rights or explicitly exclude it.
4. Configure and verify CNIG MDT05 acquisition and spatial coverage.
5. Make the hourly forecast provider available under the commercial operating mode.
6. Run a time-aligned, independent backtest for the actual snowpack forecast against observations, with baselines and out-of-sample metrics.
7. Build a clean, reproducible commercial artifact with SBOM, licence audit and transfer instructions.
8. Obtain a paid pilot, signed contract or comparable buyer offer, or complete an adjusted replacement-cost study with auditable hours.

## Pricing distinction

The previously proposed **€12,500 + VAT pilot fee** is a proposed price for a defined development and delivery service. It is not evidence that the source code or company asset is currently worth €12,500, and it does not establish a sale price above that amount.

**Valuation rule:** do not raise the stated value to meet a target. Raise it by closing the technical and commercial gates above, then calculate the value from evidence.
