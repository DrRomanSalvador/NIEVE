# NIEVE Free-source MVP

This is a public-source decision-support dashboard for Formigal and Panticosa, built around public data sources and a six-hour weather-forecast refresh pipeline. A browser-local journal records manually entered decisions and outcomes; it is not shared or centrally persisted. It is not the calibrated snowpack predictor in the main backend.

## What it publishes

Eight versioned JSON contracts feed ten mobile-first panels:

- Conditions and forecast
- OpenStreetMap piste/lift geometry and resort centres
- Snapshot history
- Modelled screening alerts
- Resort comparison
- Weather-window planner
- PDF-ready executive report
- Source reliability and blocked-source register

## Sources and limits

| Source | Use | Limit |
|---|---|---|
| MET Norway Locationforecast 2.0 | Hourly and multi-day weather forecast for each resort | Global model resolution approximately 9 km; forecast, not station observation; altitude parameter adjusts temperature only, not wind; wind requires caution in complex terrain; snow depth and snowfall remain null |
| OpenTopoData SRTM90m | Approximate centre elevations | Free public API (1 request/second, 1,000/day); SRTM v3 / USGS attribution; commercial-reuse conditions are not explicit on the API page; not official piste or lift geometry |
| Overpass / OpenStreetMap | Community piste and aerialway geometry | ODbL 1.0 attribution/share-alike; coverage may be incomplete; not operator-certified cartography |
| Nominatim | On-demand geocoding in server mode | ODbL 1.0 for OSM data; separate Nominatim usage policy; disabled in static-only deployment |

AEMET CAP, SAIH, Sentinel and direct ECMWF ingestion are not yet active adapters in this free MVP; they remain in the source integration catalogue with their current access and product requirements. Open-Meteo's free API is not yet integrated. Its non-commercial scope may support a non-commercial prototype when its terms are followed; this does not establish commercial-use or redistribution rights for a later commercial release. The Formigal Weather portal remains separately blocked from calculations until its upstream hosted API plan and applicable data rights are verified; a portal-level CC BY 4.0 claim alone is insufficient.

## Alert and planner semantics

- Precipitation screening alert: 20 mm over a complete, contiguous 24-hour forecast interval. Incomplete intervals do not produce a precipitation total.
- Wind screening alert: maximum gust at or above 60 km/h, only when 24 consecutive hourly gust values are present. Wind coverage is evaluated independently from precipitation coverage.
- Stale fallback forecasts do not generate alerts or favourable planning windows.
- The planner estimates wet-bulb temperature with a psychrometric equation using MET Norway temperature/humidity and sea-level pressure reduced to the effective forecast-point altitude with a standard-atmosphere approximation. It counts only consecutive hourly intervals whose wet-bulb values at both endpoints are at or below -2 °C.
- These three thresholds are unvalidated prototype defaults, not operator-approved limits. The altitude pressure reduction and wet-bulb estimate are derived quantities and have not been independently field-validated. Alerts are not official warnings. Planner output is not machine-performance or snowmaking-production advice.
- No alert does not mean no risk. Missing or incomplete data remain explicit.

## Freshness and persistence

- MET Norway Locationforecast for Spain is refreshed no more often than every six hours, matching the global product update cadence. This is stricter than the API's minimum three-hour interval for identical requests; the pipeline also honours HTTP Expires and sends conditional If-Modified-Since requests. For locations outside the Nordic region, MET Norway documents a six-hour update interval; NIEVE calls the MET Norway API, not a direct ECMWF endpoint.
- Browser re-queries the latest published contracts every five minutes while the page is visible.
- Forecast freshness limit: 480 minutes, measured from the provider's `properties.meta.updated_at` model timestamp (not the time NIEVE downloaded it). Beyond that, the source is stale and the alert/planner engines abstain.
- OSM geometry is cached for up to 24 hours; elevation data for up to seven days. Partial provider responses use shorter retry windows.
- Up to 168 six-hour refresh snapshots (about 42 days) are retained in the deployment data branch. Each snapshot stores forecast and alert-evaluation status/count; it does not record operator decisions or observed outcomes and is not a scientific backtest dataset.
- Refresh is best-effort. There is no uptime SLA, guaranteed alert delivery or push notification service.

## Operations runbook

See [OPERATIONS_RUNBOOK.md](OPERATIONS_RUNBOOK.md) for deployment prerequisites, data freshness rules, alert interpretation, stop-use conditions, and the operator journal boundary.

## Operator decision log

The browser dashboard includes a manual decision/outcome journal. Entries capture the resort, entry type, action/result, optional alert reference, operator note, forecast snapshot/model/retrieval timestamps, model freshness and alert-evaluation status visible when the entry is created. Each screening alert can prefill a linked decision entry. The journal groups manual outcomes by resort and alert reference and counts confirmed, not confirmed, unknown and pending entries; it does not calculate accuracy or predictive skill. The interface does not edit or delete entries; imports merge by entry ID and reject malformed or duplicate IDs.

**Storage boundary:** this journal is stored in the current browser's localStorage only. It is not sent to NIEVE, shared with another operator, synchronized between devices, backed up by the service, or tamper-evident. Browser data clearing, private browsing, storage eviction, or device loss can remove it. Export JSON backups and store them under the operator's own records policy. Imported notes are human-entered evidence and are not independently verified by NIEVE. This is not a central audit trail or an operational incident-management system.

## Run locally

From the repository root:

```bash
python -m pip install -r mvp/requirements.txt
cd mvp
SNAPSHOT_DIR=./data/raw NIEVE_USER_AGENT="NIEVE-MVP/1.0 (+https://github.com/aramonnieve/NIEVE/issues)" METNO_TERMS_ACCEPTED=true uvicorn server:app --host 127.0.0.1 --port 8000
```

The service performs an initial refresh and then refreshes every six hours. Manual `POST /api/refresh` is disabled unless `NIEVE_REFRESH_TOKEN` is configured; requests must send that value in the `X-Nieve-Refresh-Token` header.

## Static deployment

`scripts/refresh_free_mvp.py` fetches and validates the sources. `scripts/build_free_mvp_site.py` creates a static bundle. The scheduled GitHub Actions workflow runs every six hours and publishes the eight-contract bundle to the `deploy` branch when at least one resort independently meets the readiness gate (fresh provider model, at least 24 rows, 7 forecast days, required-variable coverage, and 7 daily aggregates; a transient retrieval error may use a last-good model only while its timestamp remains under eight hours). A ready resort is not blocked by the other resort: the latter is published as explicitly stale/partial/unknown, with its alerts and planning outputs suppressed. If neither resort passes, the publication is rejected and the previous bundle remains until its eight-hour freshness guard suppresses stale outputs. `render.yaml` describes a static site serving that branch. No always-on backend, database or persistent disk is required for the static dashboard. Partial publication is an availability fallback, not MVP acceptance: the release is not accepted until Formigal and Panticosa both pass the independent readiness gate in the same fresh publication.

MET Norway data are attributed under CC BY 4.0; the application links to the provider and licence and identifies NIEVE's transformations (unit conversions and derived wet-bulb estimates). Requests use a project contact URL, four-decimal coordinates, the provider's `updated_at` model timestamp, and HTTP `Expires` / `Last-Modified` caching. The Formigal point is operator-supplied at 42.7771, -0.3593 and 1,800 m. Panticosa retains the coordinate from the existing repository configuration (42.7044, -0.2753), which is explicitly marked as not independently verified; its altitude comes from the MET Norway model grid, with no hardcoded station altitude. HTTP 429 responses stop the request cycle without retry.

MET Norway's Terms of Service require acceptance by a human with authority before API use. No agent or workflow accepts those terms. Before live refresh, an authorized human must read and accept [the MET Norway Terms of Service](https://docs.api.met.no/doc/TermsOfService), then set the GitHub Actions repository variable `METNO_TERMS_ACCEPTED=true`. The workflow fails closed if that variable is absent. The contact URL in the User-Agent is the repository's public issue tracker.

The dashboard is refreshed on a six-hour global forecast cadence, not a real-time telemetry system. The browser re-reads the latest published contracts every five minutes while visible; this does not increase provider refresh frequency. After the first successful refresh creates the `deploy` branch, connect the Render Static Site described in `render.yaml` to that branch. The six-hour refresh uses standard GitHub-hosted runners for a public repository. GitHub documents these standard public-repository runners as free; changing this repository to private while its included Actions compute is exhausted stops the schedule. Render static hosting is free within its workspace bandwidth/build allowances; Render Cron Jobs are not used.

## Acceptance boundary

This free MVP is an experimental public-source weather and map dashboard with conservative screening logic. It is not certified or scientifically calibrated and is not suitable as the sole basis for operational or safety decisions. It does not measure snow on pistes, infer piste opening, assess avalanche danger, optimise machine output, provide operator-authenticated decision workflows, or claim calibrated predictive accuracy. No independent market comparison, operational backtest, or reliability audit has established a valuation above €10,000 or superiority over commercial products; no such claim is made. No market valuation or superiority claim is made without independent comparison and validation.
