# SOURCE VALIDATION EVIDENCE

**Repository:** `aramonnieve/NIEVE`  
**Validation branch:** `source/integration`  
**Base commit:** `2ceafc09fae9200ce4acb09aea0d14f20bbafc36`  
**Production:** untouched by this branch and workflow.

## Status rules

A source is LIVE only after ACCESS, DOWNLOAD, PARSE, NORMALIZE, PERSIST, USE and TEST are all evidenced. A successful network probe or parser test alone is not LIVE. A skipped job is never PASS.

| Source | ACCESS | DOWNLOAD | PARSE / NORMALIZE | PERSIST | USE | TEST | Current classification |
|---|---|---|---|---|---|---|---|
| SAIH Ebro | Public station pages; no API credential identified in adapter | Live page probe exists; must yield non-null rows | Existing parser emits UTC timestamps and cm/mm units | Not established by live probe | No verified predictor/backtest consumption | Parser tests and new live job | PARTIAL, pending DB and USE |
| ERHIN | Official GIS URLs identified; MITECO robots policy must be verified; field-campaign terms are CONDITIONAL | No new authorized GIS payload download evidenced | Existing local campaign parser validates digitized records; not proof of fresh download | Not established | Historical records not admitted to backtest | New fail-closed access gate | BLOCKED until access and product-level terms are confirmed |
| Sentinel-2 | Anonymous Earth Search STAC/AWS COG path; CDSE credentials are not required for this adapter | Existing probe downloads COG windows | Existing adapter computes NDSI and SCL QA, including cloud/shadow exclusions | Not established | No verified predictor/backtest consumption | Existing processing tests and new live job | PARTIAL, pending legal review, DB and USE |
| ECMWF AIFS | ECMWF Open Data mirror; no credential requirement in current adapter | Existing probe downloads AIFS/IFS GRIB2 | Existing adapter decodes GRIB2 and normalizes model fields/lead times | Not established by live probe; NWP schema migration is separate | Current adapter explicitly does not feed production snow engine | Existing GRIB probe and new live job | PARTIAL, pending DB schema, integration and USE |

## Commands run by the live workflow

- SAIH: `python scripts/probe_saih_telenivometers.py`; then require at least one non-null observation in `artifacts/saih-telenivometer-live-probe.json`.
- ERHIN: retrieve `https://www.miteco.gob.es/robots.txt` and check permission for the official GIS download URL. No robots bypass. Failure to retrieve robots is BLOCKED, not PASS.
- Sentinel-2: `python scripts/probe_public_sentinel2.py --output artifacts/sentinel2-live-probes.json`.
- ECMWF: `python scripts/probe_ecmwf_open_data.py --output artifacts/ecmwf-live-probe.json --raw-dir artifacts/raw-grib`.
- Persistence gate: requires GitHub secret `SOURCE_VALIDATION_DATABASE_URL`; production Railway URLs are explicitly refused.

## Important limits

This workflow deliberately separates source acquisition from persistence. The current source adapters and probe scripts are not proof that source rows are in PostgreSQL or consumed by the predictor. Until a dedicated non-production database is configured and the ingestion/use path is implemented and tested, none of these sources may be labelled LIVE. SAIH point measurements, ERHIN historical field campaigns, Sentinel-2 snow-cover classifications and ECMWF forecasts remain distinct data classes and must not be interchanged.

No independent prediction-observation pairs or backtest metrics are claimed here.
