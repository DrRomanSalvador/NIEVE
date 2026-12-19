# Valuation reassessment — 19 December 2026

**Asset:** NIEVE, repository `aramonnieve/NIEVE`  
**Evidence baseline:** main commit `835196dd8d329a4553c5d7ca74650b5af6e8c8fb`, deployed on Railway.  
**Question:** can the current asset be represented as realistically worth more than €12,500?

## Conclusion

The latest engineering work materially improves the asset: the live service is deployed, the fusion API is available for both domains, official AEMET alerts respond, hourly observations are now verified for Formigal and Panticosa, and ECMWF NWP values are persisted in PostgreSQL.

That is a real increase in technical maturity compared with a repository containing only adapters and planned integrations.

**The available evidence still does not justify asserting a current market value above €12,500.** The product currently returns `prediction_status=UNAVAILABLE` when no approved hourly forecast provider is configured. CLMS raster acquisition still has zero verified assets and no successful acquisition; the post-Expat verifier failed again on the current deployment. CNIG MDT is unavailable, live SAIH is partial, and the snowpack model has no independent forecast-skill validation.

Recent station observations improve the input evidence layer; they do not prove that the snowpack forecast is accurate.

## What has demonstrably increased value

1. **Deployed software:** exact production commit is tracked and CI passes.
2. **Unified evidence contract:** Formigal and Panticosa fusion endpoints preserve independent evidence when the forecast provider is unavailable.
3. **Official alert integration:** AEMET CAP endpoint responds successfully.
4. **Live observations:** official AEMET OpenData provides recent hourly observations for both verified stations, with timestamps no older than 12 hours.
5. **NWP data asset:** 33 ECMWF runs and 2,574 values persisted, with a latest valid time of 24 December 2026.
6. **Source fusion:** AEMET, SAIH, ERHIN, DEM and Sentinel-2 evidence layers are represented in the production fusion contract.
7. **Baseline methodology:** annual ERHIN data has temporal and spatial holdout calculations, correctly labelled as baseline rather than forecast validation.
8. **Automated quality controls:** main CI and free-execution policy pass on the deployed commit.

## What prevents a defensible >€12,500 valuation today

| Gate | Current evidence | Valuation consequence |
|---|---|---|
| Live hourly forecast | No approved commercial forecast provider; prediction unavailable | No commercially usable forecast claim |
| CLMS raster | Current Railway verifier FAILED: 0 assets, no successful acquisition, checksums false | Satellite snow product not operational; runtime requires manual investigation |
| AEMET daily history | No separate persisted daily-history proof | Historical observation layer incomplete |
| SAIH | Partial live context; access terms and full time series not established | Cannot value as a complete independent live stream |
| CNIG MDT05 | Unavailable | Terrain-derived elevation/slope layer incomplete |
| Sentinel-2 | Catalogue and fusion layer; full processed persistence not proven | Do not claim continuous processed snow cover |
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

1. Resolve the repeated CLMS COG runtime failure, then prove raster acquisition, persistence and matching checksums.
2. Add and verify a commercial hourly forecast provider.
3. Obtain and document live SAIH access rights or explicitly exclude it.
4. Configure and verify CNIG MDT05 acquisition and spatial coverage.
5. Prove Sentinel-2 processed raster persistence and coverage.
6. Run a time-aligned, independent backtest for the actual snowpack forecast against observations, with baselines and out-of-sample metrics.
7. Build a clean, reproducible commercial artifact with SBOM, licence audit and transfer instructions.
8. Obtain a paid pilot, signed contract or comparable buyer offer, or complete an adjusted replacement-cost study with auditable hours.

## Pricing distinction

The previously proposed **€12,500 + VAT pilot fee** is a proposed price for a defined development and delivery service. It is not evidence that the source code or company asset is currently worth €12,500, and it does not establish a sale price above that amount.

**Valuation rule:** do not raise the stated value to meet a target. Raise it by closing the technical and commercial gates above, then calculate the value from evidence.
