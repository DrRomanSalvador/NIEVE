# Commercial build proof — NOT YET GENERATED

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
