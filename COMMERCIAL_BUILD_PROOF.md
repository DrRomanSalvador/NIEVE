# Commercial build proof — BLOCKED / NOT GENERATED\n\nReference source commit: `0d2fcbb0baff0d2c3dddb80ad0915116752b95f5` (production deployment `1d05f65a-fbb7-486c-9036-569031a5c5b9`, SUCCESS). This is not a commercial distribution build.

## Required proof

The commercial distribution must be built from a deterministic allowlist and exclude the legacy Open-Meteo adapter module and any package/configuration that can invoke Free or Customer API endpoints.

The release job must:
1. Build the commercial ZIP from the exact candidate SHA.
2. Inspect the archive file list and fail if the legacy adapter or disallowed config is included.
3. Search every decompressed archive member for the case-insensitive patterns `open-meteo`, `customer-api`, and `api.open-meteo`.
4. Fail on any match and preserve the grep report.
5. Test the commercial runtime path to confirm no legacy provider request is made.
6. Record archive SHA-256, source SHA, file inventory, command, exit code and workflow run URL.

## Current status

BLOCKED. No commercial ZIP has been generated or downloaded in this intervention. No grep result is claimed. The code in the current branch still contains the legacy adapter in `backend/app/weather.py`, and the frontend/docs reference Open-Meteo. PR #191 closes a runtime ingestion path under `PILOT_COMMERCIAL_MODE`; it does not physically remove every legacy reference from the repository. Do not claim physical exclusion until the deterministic bundle and grep test pass.

A full product build cannot simply delete `weather.py` from the application without checking all imports and preserving demo/runtime behavior. The allowlist must be defined with the actual application entrypoints and tests.


## Runtime gate applied in branch

The fail-closed commercial-mode changes from PR #191 have been copied into this valuation branch (not merged to main):
- continuous ingestion returns DISABLED before importing the legacy weather client when PILOT_COMMERCIAL_MODE=true;
- scheduled legacy weather ingestion returns DISABLED in commercial mode;
- hourly weather prediction routes return HTTP 403 in commercial mode;
- frontend reads pilot_commercial_mode from /api/health and disables public/commercial hourly selection and refresh in that mode;
- .env.commercial.example sets PILOT_COMMERCIAL_MODE=true, and docker-compose.yml exposes the variable.

Regression tests from the PR were copied into backend/tests and the E2E specs were updated. They have not been run on this branch. The legacy adapter file backend/app/weather.py remains in the source tree. Other source and frontend references also remain. This is a runtime fail-closed gate, **not physical adapter removal** and not a passed ZIP grep.
