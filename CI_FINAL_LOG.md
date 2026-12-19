# CI evidence log — FULL-CLOSE

Baseline commit: 280ce77601d9e4aaab37ad70ed7f040da4445abc
Branch: valuation-up-20261219
Cut-off: 19-12-2026
No production deployment or database mutation performed.

## Historical run 50507888284

| Job | Conclusion | Detail |
|---|---|---|
| governance | FAILURE | Lychee/classification step exit 1; three fatal URLs; seven transient/timeout URLs classified NO_VERIFICADO |
| test | SUCCESS | Python test job passed |
| postgres-integration | SUCCESS | Isolated PostgreSQL integration passed |
| w42-audit | SUCCESS | Audit passed |
| postgis-schema-integration | SUCCESS | PostGIS integration passed |
| browser-e2e | FAILURE | 116 passed, 18 failed across 3 engines × 3 viewports |
| commercial-package | SKIPPED | Dependency job did not run |
| artifact upload | FAILURE | GitHub Actions artifact storage quota exhausted |

### Browser E2E root assertions

- frontend/e2e/public-mode.spec.js:37: expected source option open_meteo disabled; received enabled.
- frontend/e2e/s9j-acceptance.spec.js:246: same disabled-state assertion failed.
- Each underlying assertion repeated across the nine browser/viewport projects.
- E2E workflow attempted to upload 224 files and failed with GitHub Actions artifact storage quota exceeded.

### Governance link-audit details

- Open-Meteo Customer endpoint returned 401; it is not a valid unauthenticated documentation URL.
- AEMET OpenData root redirected to a 404; source reference changed in this branch to the official AEMET OpenData documentation page.
- CHE portal returned 403; now treated as access-restricted / NO_VERIFICADO, not as evidence of a broken service.
- MITECO catalogue links returned TLS UnknownIssuer; classifier now marks TLS certificate verification failures NO_VERIFICADO.
- CNIG returned 502 and SAIH timed out; these remain NO_VERIFICADO.
- Seven transient/timeouts are not counted as verified working links.

## Changes committed on valuation-up-20261219

- Fast CI workflow retains Python, PostgreSQL and PostGIS jobs; browser E2E and dependent commercial-package job were removed from the pull-request fast workflow.
- New manual E2E workflow has 1-day artifact retention and uploads only a concise report/context.
- Empty-dataset fail-closed backtest check added to fast CI.
- Governance classifier now separates access/parameter restrictions and TLS failures from confirmed broken links.
- AEMET documentation link corrected.
- No new CI run was launched: the prior artifact quota is exhausted and zero-cost availability of additional GitHub-hosted runner minutes is not verified. No paid runner used.

## Current conclusion

CI PASS is not established. Workflow design has been changed but has not been executed on the current branch. The browser E2E assertions themselves remain unresolved; moving them to manual execution does not make them pass. No final successful run log exists for this branch.


## Subsequent branch changes

After recording the historical failure, the branch now contains:
- runtime fail-closed commercial-mode changes copied from PR #191 into backend ingestion/scheduler/API paths and frontend;
- regression tests and updated E2E expectations from PR #191;
- governance classifier correction for HTTP access/parameter restrictions and TLS failures;
- fast workflow split and manual E2E workflow with one-day artifact retention;
- empty-dataset backtest fail-closed assertion in fast CI.

None of these changes has been executed in GitHub Actions on this branch. They are implementation changes, not test results. The 18 historical browser failures are not marked fixed until a manual E2E run passes. The PR #191 CI itself had failed checks; its code was copied selectively and remains unverified.
