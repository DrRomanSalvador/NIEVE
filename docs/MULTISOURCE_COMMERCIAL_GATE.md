# Multi-source commercial gate — 2026-12-19

## Implemented
- Provider-neutral contract: current, forecast, historical, snow, health.
- Variable-specific priority resolver with commercial filtering, fallback provenance and explicit no-data state.
- Adapters around existing AEMET mountain bulletin, CLMS catalogue, ERHIN GIS inventory and CHE-SAIH telenivometers; Aramón link-only; Open-Meteo paid and blocked-free adapters.
- Unit tests for fallback, commercial filtering and no-data behaviour.
- Source/licence inventory in SOURCES.md.

## Release blockers
- Resolver is not yet wired into production forecast_bundle or simulation path. backend/app/weather.py still contains the legacy direct Open-Meteo HTTP implementation.
- No ERA5-Land/CERRA ingestion adapter exists. Existing ecmwf_open_data.py is a separate numerical forecast feed, not ERA5-Land/CERRA reanalysis.
- CLMS adapter only discovers catalogue metadata; it does not download/process raster pixels.
- ERHIN and CHE-SAIH adapters are blocked commercially pending dataset-specific terms.
- AEMET adapter is limited to mountain bulletin and retains the logo/legal-note requirement.
- No health endpoint, UI freshness indicator, PDF provenance report, alert deduplication, piste/lift commercial status, screenshots or end-to-end live fallback test.
- Added a fail-closed guard: when COMMERCIAL_BUILD=true, legacy mode=public raises instead of calling Open-Meteo Free. The deployment/build pipeline does not yet enforce this variable, and the production forecast path is not yet routed through the resolver. Therefore the guard is not proof that an existing deployment or artifact excludes Open-Meteo Free.
- Tests have not been run. No workflow or Railway deployment was run. No production service, database, secrets or variables were changed.

## Decision
STATUS: BLOQUEADO. Do not build or sell a commercial ZIP until the runtime uses this resolver, two independent commercially permitted providers cover the same requested variable and pass a real fallback test, all visible values expose source/freshness, Open-Meteo Free is excluded by CI, and unresolved source rights are closed.
