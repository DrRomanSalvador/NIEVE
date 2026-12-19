# Commercial build proof — NIEVE

Date: 2026-12-19
Branch audited: `feat/multisource-free-main-20261219`
Audited source commit: `c53cec541df4d3677bd12ba3865eacce5f7f7a76`

## Status: BLOCKED — NO COMMERCIAL ARTIFACT

- ZIP: NOT GENERATED.
- ZIP SHA-256: NOT AVAILABLE.
- Open-Meteo exclusion grep: NOT RUN (there is no ZIP to scan).
- `PILOT_COMMERCIAL_MODE=true`: not established as a build-time exclusion mechanism.
- Physical exclusion of Open-Meteo Free adapter/source: NOT PROVEN.
- Paid API keys/endpoints: no values inspected or included by this audit; absence from an artifact cannot be certified because no artifact exists.
- The current prediction path imports `forecast_bundle` from `backend/app/weather.py`, which still contains direct Open-Meteo Free and paid endpoint logic. A runtime guard is not physical exclusion from a ZIP.
- The Dockerfile copies the entire `backend/app` directory. Therefore the source containing the legacy Open-Meteo call path remains within the backend image build context.

## Required proof before release

1. Replace the production prediction path with the provider-neutral interface and remove legacy Open-Meteo direct-call code from the commercial build context.
2. Produce the commercial ZIP in a standard `ubuntu-24.04` GitHub Actions job only after the repository's zero-cost Actions allowance is verified.
3. Run a case-insensitive archive scan for `open-meteo`, `api.open-meteo`, and `customer-api`; fail the build on any match.
4. Scan the archive for credential-like values and endpoint configuration; record command output, artifact SHA-256, workflow run ID, and commit SHA.
5. Do not mark the product commercially cleared until the above checks and application-level tests pass.

No CI run, ZIP generation, ZIP scan, PR, merge, or production deployment was performed in this audit. Cost: €0.00.


## AEMET OpenData update — 2026-12-19
AEMET's free OpenData API now has a read-only client and routes for conventional station observations, municipal daily/hourly forecasts and the official nivological forecast. This does not change the commercial-artifact status above: no API probe, test execution, ZIP build, archive scan or physical Open-Meteo exclusion has been verified. AEMET products remain separate from the 336-hour simulation input until a source-native, schema-validated hourly forecast adapter is implemented.
