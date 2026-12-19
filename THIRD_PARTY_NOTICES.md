# THIRD-PARTY NOTICES — NIEVE

## Software inventory

The repository's direct Python requirements are declared in `backend/requirements.txt` and `requirements-docs.txt`; the Node manifest at repository root declares `@playwright/test`. These manifests are not a complete resolved dependency graph. Transitive packages, hashes, licence texts and exact installed versions have not been fully enumerated in this review.

See `SBOM.json` for a deliberately partial direct-declaration inventory. It must not be represented as a complete SBOM or used as a legal clearance certificate.

## Data and external services

- **AEMET OpenData:** public-sector reuse framework; product-specific terms and attribution must be retained. No endorsement implied.
- **ECMWF Open Data:** applicable open-data subset under CC BY 4.0; attribution and disclaimer required. Licence does not prove that the local connector persists or serves data.
- **Copernicus Sentinel / CLMS:** Copernicus data policy and product-specific terms apply; attribution required. Each CLMS product, processing level, QA mask and derivative must be checked separately.
- **ERA5-Land / CERRA:** Copernicus/ECMWF reanalysis products; historical modelled context, not live observations or independent local ground truth.
- **MITECO ERHIN:** GIS inventory reuse with attribution is identified for specified cartographic datasets; field campaign series require product-level rights and provenance checks.
- **CHE-SAIH:** conditions for the exact historical export and commercial redistribution are not established in this evidence set.
- **Aramón:** reports, piste/lift status, maps and webcams are excluded from commercial ingestion and redistribution until written permission.
- **Open-Meteo Free:** non-commercial only; blocked from commercial builds.
- **Open-Meteo paid:** no subscription or paid endpoint is configured; excluded under the €0.00 budget.

## Software dependency caveat

Dependency names and declared version pins/ranges are listed in SBOM.json. Obtain the actual lockfiles or resolved environment, generate a complete CycloneDX/SPDX SBOM with hashes, and review each licence before release or transfer. Do not infer a licence from package name alone.
