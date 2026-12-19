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
