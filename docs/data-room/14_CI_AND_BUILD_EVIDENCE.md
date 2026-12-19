# CI and commercial build evidence

## Run 50507888284

- governance: FAILURE. Link audit classified three destinations as fatal; seven transient/timeout cases were classified NO_VERIFICADO.
- test: SUCCESS.
- postgres-integration: SUCCESS.
- w42-audit: SUCCESS.
- postgis-schema-integration: SUCCESS.
- browser-e2e: FAILURE — 116 passed, 18 failed across nine browser/viewport combinations; two underlying assertions repeat in the matrix.
- e2e artifact upload: FAILURE — GitHub Actions artifact storage quota exhausted.
- ecmwf-live-probe and aramon-caaml-live-probe: SKIPPED.
- commercial-package: SKIPPED.

The browser failures include the UI enabling the Open-Meteo option where the test expects it disabled in public/commercial-safe mode. This is a functional failure, not a flaky test to suppress.

The governance job's observed fatal destinations included:
- Open-Meteo customer API endpoint returning 401 (remove paid API endpoint from commercial-facing source docs; it is not used).
- AEMET API root URL redirecting to a 404 (replace with the official AEMET OpenData documentation URL).
- A CHE portal URL returning 403 (classify as access-restricted/NO_VERIFICADO, not as proof that the service is absent).

Two MITECO catalogue links returned TLS UnknownIssuer, and several CNIG/SAIH endpoints returned 502/timeouts. Those are not confirmed broken links; keep them NO_VERIFICADO.

## Status

CI is not globally green. No new run has been launched in this intervention because the account's free Actions allowance/storage situation is not confirmed as zero-cost for another runner. No paid runner has been used. No commercial ZIP or grep proof exists yet.


## FULL-CLOSE branch changes

The branch now applies the runtime commercial guard in the ingestion scheduler, continuous ingestion, prediction API and frontend. It adds regression tests and updated browser expectations. These changes have not been executed on the branch. Fast CI now excludes browser E2E; a separate workflow_dispatch E2E workflow retains a concise artifact for one day. The ZIP grep checker exists, but no commercial archive has been generated and physical removal of the legacy adapter is not implemented. SBOM remains partial.
