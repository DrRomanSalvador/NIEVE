# THIRD-PARTY NOTICES — NIEVE

**Status:** PARTIAL INVENTORY — NOT A COMPLETE SBOM OR LICENCE AUDIT.

## Manifests found at baseline

- `backend/requirements.txt`: Python direct requirements.
- `package.json`: Node direct development dependency `@playwright/test@1.57.0`.
- Additional Docker, frontend, OS, CI action and runtime dependencies may exist and must be inventoried from the full repository and lockfiles.

## Direct Python requirements

`fastapi`, `uvicorn[standard]`, `httpx`, `httpx2`, `httpcore2`, `pydantic`, `numpy`, `psycopg[binary]`, `pytest`, `rasterio`, `python-multipart`, `pyproj`, `pypdf`, `reportlab`, `ecmwf-opendata`, `eccodes`, `boto3`.

## Direct Node requirement

- `@playwright/test@1.57.0`.

## Licence status

No exact direct/transitive licence inventory is certified in this document. The manifests alone do not prove the licence of every resolved version or transitive dependency. A CycloneDX SBOM and licence scan must be generated from lockfiles and the exact build environment; missing lockfiles, vendored code, Docker base images, GitHub Actions and system packages must be recorded.

Do not infer that all components are permissively licensed. Do not redistribute components until their applicable notices and obligations have been checked.

## Not included in this inventory

External datasets, maps, raster products, station observations, forecast model data, documents, imagery, logos, fonts, and any content fetched at runtime. See `DATA_LICENSES.md`.
