# NIEVE — evidence ledger

## Multi-source commercial gate — 2026-12-19
- Branch: feat/multisource-free-20261219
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