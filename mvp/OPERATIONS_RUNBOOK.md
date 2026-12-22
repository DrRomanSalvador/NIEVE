# NIEVE Free MVP — Operations runbook

## Scope and operating boundary

This runbook applies to the static free MVP for Formigal and Panticosa. It is a forecast-screening and map dashboard, not an official resort operations system, snow-depth observation network, piste-opening feed, avalanche-warning service, or certified safety instrument.

Do not use the dashboard as the sole basis for opening/closing pistes, avalanche decisions, staffing commitments, snowmaking execution, or public safety communications. The screening thresholds are unvalidated defaults and must be approved and backtested by the operator before operational use.

## Before first publication

1. An authorised human must read and accept the current MET Norway Terms of Service. NIEVE does not accept terms on behalf of an organisation.
2. Only after that acceptance, an authorised repository administrator must set the repository Actions variable METNO_TERMS_ACCEPTED to the exact value true.
3. GitHub Actions must be enabled for the public repository. The scheduled refresh is every six hours; the static browser re-queries the published bundle every five minutes while visible.
4. A Render Static Site must be configured from the deploy branch using the settings in render.yaml. The service is static; no always-on application server, database, or paid infrastructure is required by this MVP.
5. Run the validation and browser E2E workflows successfully before treating the release as accepted.

If the terms variable is missing or not exactly true, refresh fails closed. Do not remove the gate or reuse provider data before human acceptance.

## Data cadence and freshness

| Data | Source | Refresh / expiry rule |
|---|---|---|
| Resort forecast | MET Norway Locationforecast 2.0 | Provider model cycles are approximately six-hourly; a model run is stale at eight hours |
| Piste/lift geometry | Overpass / OpenStreetMap | Re-query no more than once per 24 hours |
| Approximate elevation | OpenTopoData SRTM90m | Re-query no more than once per seven days |
| Geocoding | Nominatim | Disabled in the static MVP; on-demand only in server mode |
| Browser contract check | Static JSON bundle | Every five minutes while the page is visible; this does not create a new provider forecast |

The page recomputes model age and required-variable coverage independently for each resort. At eight hours, or when required coverage fails, the affected resort is marked stale/partial and its alerts and planning windows are suppressed. The other resort remains independently evaluable; the aggregate status is partial.

A failed refresh does not update the deploy branch; the static site continues to show the last successful publication. The dashboard does not display the latest failed workflow attempt. Check the GitHub Actions run history and the last successful retrieval timestamp. The cached forecast remains within the freshness window only while its provider model timestamp is under eight hours old and every coverage gate passes; it is not a successful new refresh. A successful browser fetch is not proof of a fresh provider model. Check the provider model timestamp, retrieval timestamp, freshness state, source status, and resort-specific coverage.

## Readiness and publication

The scheduled publication gate requires all eight JSON contracts to be present and from one refresh generation. It evaluates each resort independently: at least 24 forecast rows, seven forecast days, sufficient required-variable coverage, seven daily aggregates, a fresh provider model and either an available source or a transient retrieval error with a last-good model still under eight hours; blocked/disabled sources do not pass. If both resorts pass, publication status is AVAILABLE. If only one passes, publication status is PARTIAL and only that resort's alerts/planning outputs remain active. If neither passes, publication is rejected and the previous bundle remains; the browser freshness guard suppresses stale outputs when model age exceeds eight hours.

The optional API-server mode exposes /health as a liveness check and /ready as its readiness check; /ready returns 200 with AVAILABLE when both resorts pass, AVAILABLE_WITH_WARNINGS when both pass using a fresh last-good model after a transient retrieval error, PARTIAL when only one passes, and 503 when neither passes. The static Render deployment does not expose those API routes: its publication gate runs in GitHub Actions. A complete cockpit shows 8/8 contracts; publication status may be AVAILABLE or PARTIAL. A partial state means the affected resort is suppressed, not that it is safe.

## Alert interpretation

- Precipitation and wind-gust signals are screening rules over forecast intervals, not official warnings.
- The current defaults are 20 mm over a complete 24-hour precipitation window and 60 km/h maximum gust. They are marked UNVALIDATED_DEFAULTS_NOT_OPERATOR_APPROVED.
- Wind screening requires 24 consecutive hourly gust values. Missing gust values disable that signal; they do not mean calm wind.
- Precipitation is accumulated only when interval coverage is complete and contiguous. Partial windows are not represented as full 24-hour totals.
- No alert means only that no configured screening threshold was evaluated as exceeded with sufficient data. It does not mean safe conditions.
- Uncertainty is not probabilistically calibrated. No probability of an event is implied.

## Source restrictions

The Formigal Weather portal, Open-Meteo hosted free API, AEMET, SAIH, Sentinel, and direct ECMWF ingestion are not active inputs in this free MVP. Formigal Weather remains blocked until its upstream API plan and commercial redistribution rights are independently verified. Do not bypass these source gates by copying stale snapshots into active contracts.

OpenStreetMap data require ODbL attribution. MET Norway data require CC BY 4.0 attribution and human acceptance of its service terms. OpenTopoData's public API limits are recorded, but commercial-reuse terms are not independently established; no commercial-rights claim is made for that service.

## Operator decision journal

The decision/outcome journal is stored in the current browser's localStorage only. It is not shared, synchronised, centrally backed up, or tamper-evident. Each alert can prefill a decision entry. Operators can add a manual outcome and export/import JSON backups.

Outcome counts are manually entered annotations, not verified ground truth, a backtest, or forecast-accuracy metrics. Export backups under the operator's own retention policy. Do not store confidential personal data in this browser-local journal.

## Stop / do-not-use conditions

Do not rely on current alerts or planning outputs if any of the following apply:

- The provider model timestamp is missing, in the future, or eight hours old or more.
- A resort's required forecast coverage is incomplete or its state is ERROR, STALE, PARTIAL, or UNKNOWN.
- The latest scheduled refresh failed and the operator cannot confirm the last successful model timestamp and age from the dashboard and Actions history; stop if the provider timestamp is missing, in the future, or eight hours old or more. Also stop if the licence/terms for an active source are unverified for the intended use.
- The alert contract says PARTIAL, STALE, ERROR, or UNKNOWN.
- A decision requires observed piste, snow-depth, lift, avalanche, or staffing data that this MVP does not ingest.

Record the issue and the decision taken in the local journal if appropriate. Do not infer missing observations from forecasts or from the other resort.

## Release and valuation

The MVP is not accepted until CI, browser E2E, source-term configuration, a successful fresh publication with both resorts independently ready in the same generation, and a live static deployment have all been verified. Technical MVP acceptance does not establish operational predictive reliability: before operational use, the alert thresholds require operator approval, independent backtesting against observed outcomes, and an external reliability review. No independent operational backtest, reliability audit, or market comparison has established a value above €10,000 or superiority over commercial products; no such valuation is claimed.
