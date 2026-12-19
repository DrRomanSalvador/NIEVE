# CLMS raster ingestion — operational contract

## Scope of this first production connector

This connector ingests the public Copernicus Land Monitoring Service (CLMS)
Snow Cover Extent Europe 500 m daily v1 COG catalogue. It stores native
GeoTIFF windows centred on ERHIN reference stations N002 (Izas) and N004
(Bachimaña).

Each window is nominally 20 km × 20 km. It is a regional satellite raster
sample, not a resort boundary, piste polygon, piste-level observation, snow
depth, SWE, or independent in-situ ground truth.

The 5 km Northern Hemisphere SWE product is deliberately excluded from
Formigal/Panticosa mountain-domain use. Its product specification excludes
mountainous regions and its retrieval algorithm has dependencies on in-situ
snow-depth observations.

## Acquisition and persistence

1. Download the public SCE COG catalogue and retain its SHA-256 digest.
2. Select catalogue rows with a valid acquisition date in the previous 14 days.
3. Preserve the catalogue's s3://eodata object keys and access them through
   the authenticated WAW3-1 EODATA S3 endpoint (eodata.cloudferro.com).
   Anonymous access to the legacy object endpoint returned HTTP 401 in the
   live probe and must not be used as an acquisition path.
4. Open source COGs with GDAL/rasterio /vsis3 range reads; transform the station-centred
   20 km window from metric EPSG:25830 coordinates into the source raster CRS.
5. Validate CRS, single-band structure, window dimensions and pixel availability.
6. Preserve original digital numbers and the internal validity mask. Record
   the documented scale/offset (1, -100), product flags, native CRS/resolution,
   source URL, acquisition date, retrieval time, DOI and SHA-256.
7. Write a GeoTIFF and JSON sidecar atomically to the Railway persistent volume.
8. Persist the latest ingestion state and last-known-good metadata in
   PostgreSQL continuous_feed_snapshots under
   clms_sce_raster_ingestion.

The volume mount is configured by CLMS_RASTER_VOLUME_MOUNT and must be an actual
mounted filesystem path. CLMS_RASTER_ROOT must be a child of that mount.
The code checks the operating system mount table and refuses to ingest if the
path is only an ordinary container directory, even when the persistent flag
has been set.

## CDSE S3 authentication and observed freshness

The public catalogue is discoverable without credentials, but its s3://eodata
COG objects require authenticated WAW3-1 EODATA S3 access. Configure both
CLMS_S3_ACCESS_KEY_ID and CLMS_S3_SECRET_ACCESS_KEY as Railway secrets, using
the user-specific S3 credentials issued for the CREODIAS/CloudFerro EODATA
service after the WAW3-1 transition. The secret must never be committed or sent
in chat. The runtime uses eodata.cloudferro.com with path-style addressing.

A live catalogue probe on 2026-12-17 found 3,882 catalogue rows and a latest
acquisition date of 2026-10-02. No COG fell within the connector's 14-day
operational window. Without S3 credentials, pixel retrieval returned an
explicit authentication-required status. Therefore catalogue discovery is
verified, but authenticated raster reads and current operational ingestion
are not yet verified. A historical COG must never be exposed as current
conditions.

## Runtime configuration

Required Railway configuration after the persistent volume is attached:

- CLMS_RASTER_STORAGE_PERSISTENT=true
- CLMS_RASTER_VOLUME_MOUNT=/var/lib/nieve-raster
- CLMS_RASTER_ROOT=/var/lib/nieve-raster/clms
- CLMS_S3_ACCESS_KEY_ID=<CDSE-generated S3 access key>
- CLMS_S3_SECRET_ACCESS_KEY=<CDSE-generated S3 secret key>

Obtain the user-specific WAW3-1 EODATA S3 key pair from the CREODIAS/CloudFerro
account or the transition instructions sent to its account holder. Store both
values only as Railway secrets; never commit them to GitHub or print them in
logs. The endpoint is eodata.cloudferro.com, region us-east-1, with
AWS_VIRTUAL_HOSTING=FALSE. The statement that Railway had neither key is a historical observation from the 2026-12-17 probe and is superseded by the 2026-12-19 Railway configuration audit: both variable names are now present. Their acceptance by the S3 service is not yet verified.

The volume is shared with the ECMWF raw archive. CLMS writes only under the
clms subdirectory; ECMWF uses ecmwf/raw. Do not provision a second volume.

The WAW3-1 EODATA transition announced a new user-authenticated access point,
eodata.cloudferro.com, with the transition scheduled for early October 2026.
GDAL uses AWS S3 path-style addressing with region us-east-1.
- CLMS_RASTER_INGESTION_ENABLED=true
- CLMS_RASTER_INTERVAL_SECONDS=86400
- CLMS_S3_ACCESS_KEY_ID
- CLMS_S3_SECRET_ACCESS_KEY
- CLMS_S3_SESSION_TOKEN (only if the issued credentials are temporary)
- INGESTION_ADMIN_TOKEN must already contain a strong secret.

CLMS_S3_ACCESS_KEY_ID and CLMS_S3_SECRET_ACCESS_KEY must also be added as
GitHub Actions repository secrets to enable the authenticated live COG probe.
CLMS_S3_SESSION_TOKEN is optional and is needed only for temporary credentials.
The values are never committed or printed.
Without both access key and secret key, the scheduler remains disabled and
manual/status responses report AUTH_REQUIRED.

The CLMS scheduler is independent of INGESTION_SCHEDULER_ENABLED. It waits
90 seconds after application startup, then ingests and repeats at the configured
interval (minimum one hour). A manual run is available at
POST /api/ingestion/clms-raster/run with Authorization: Bearer <INGESTION_ADMIN_TOKEN>.
Read status at GET /api/ingestion/clms-raster/status.

## Current provider evidence (2026-12-17)

The public catalogue fetch succeeded (3,882 rows; SHA-256
`3bf13a99a2360b7e2a9ded7fc2906d6ed1b104e917a7fc2812e8de6a3757e5f1`). The
latest SCE Europe 500 m COG in that catalogue was dated 2026-10-02 (VIIRS and
MODIS variants); no candidate was found in the preceding 14 days. The two
anonymous CloudFerro object reads returned HTTP 401. This catalogue is therefore
not evidence of a current SCE feed, and the raster object cannot be read until
CDSE S3 credentials are configured.

The official HR-WSI alternatives are FSC Europe 20 m, GFSC Europe 60 m, SWS
60 m and WDS 60 m. They are not integrated by this connector. They require
their own OData/Sentinel Hub collection queries, product-specific bands and
quality interpretation; do not silently substitute one product for another.

## Acceptance evidence

Do not mark this connector operational until all of the following are observed
in the deployed environment:

- The Railway volume is mounted at CLMS_RASTER_VOLUME_MOUNT and the runtime mount check returns true.
- The scheduler reports enabled, persistent storage configured and EODATA credentials configured.
- A real catalogue fetch and at least one authenticated COG window read succeed.
- At least one GeoTIFF and sidecar exist on the mounted volume.
- The SHA-256 in the sidecar matches the persisted GeoTIFF.
- PostgreSQL contains the corresponding successful snapshot.
- A second run is idempotent and reports existing assets without duplicating
  them.
- The status endpoint verifies that each persisted file exists and its SHA-256
  still matches the sidecar metadata.
- HTTP status and manual-trigger authorization behave as specified.

CI unit tests prove contracts only; they do not prove provider availability,
production persistence, or a successful runtime ingestion.

## Explicitly out of scope

The CLMS HR-WSI FSC 20 m, GFSC 60 m, SWS/WDS 60 m, and SAR wet-snow products
remain catalogue-discovery only in this change. Their product-specific
collection IDs, authenticated pixel access, quality masks, terms and raster
acquisition must be completed separately. The SWE-NH 5 km product remains
excluded from mountain-resort sampling.

No CLMS product is admitted as independent ground truth or converted into
piste-level snow depth/SWE by this connector. Commercial redistribution remains
blocked until current product-specific terms and attribution have been reviewed
and recorded.

References: [WAW3-1 EODATA transition](https://creodias.eu/announcements/important-waw3-1-eodata-transition/);
[CloudFerro S3 access configuration](https://creodias.docs.cloudferro.com/en/latest/eodata/How-to-access-EODATA-using-s3cmd-on-Creodias.html);
[GDAL /vsis3 configuration](https://gdal.org/en/stable/user/virtual_file_systems.html).


## Railway production audit — 2026-12-19

Deployment `969dff84-d203-4d44-a587-b7eae327ba1d` runs from the canonical repository `aramonnieve/NIEVE`, branch `main`. The Railway environment reports `CLMS_RASTER_INGESTION_ENABLED=true`, both S3 credential variable names present, and `storage_mount_verified=true`. These checks establish configuration and mount availability only; they do not prove that Copernicus accepted the credentials.

The deployed status check reports `UNAVAILABLE`, `has_last_success=false` and `all_asset_checksums_match=false`. The scheduled-ingestion verifier therefore fails. The 2026-12-17 catalogue probe documented 3,882 rows and a latest acquisition date of 2026-10-02, outside the connector's 14-day window. That is a plausible explanation for why the scheduler made no raster read, but the latest catalogue date must be read from the current run before treating it as the present cause. No authenticated S3 object read has been proven. Do not mark the credentials valid or the raster store persistent until a real object read, GeoTIFF write, sidecar checksum, PostgreSQL snapshot and post-restart recovery all pass.

The runtime connector now reports `NO_RECENT_PRODUCTS` when no catalogue date falls within the 14-day acquisition window, and `UNAVAILABLE` when a current candidate exists but no raster asset can be acquired. This prevents a stale catalogue from being misreported as an authentication failure.


### GitHub Actions probe — 2026-12-19 (run 50537152175)

The live COG probe fetched the public catalogue successfully: 3,882 rows, catalogue SHA-256 `3bf13a99a2360b7e2a9ded7fc2906d6ed1b104e917a7fc2812e8de6a3757e5f1`, latest acquisition `2026-10-02`, 78 days old, with two candidate S3 objects. Its runner environment showed `CLMS_S3_ACCESS_KEY_ID`, `CLMS_S3_SECRET_ACCESS_KEY` and `CLMS_S3_SESSION_TOKEN` as empty. Result: `EODATA_S3_OBJECTS_DISCOVERED_AUTH_REQUIRED`; no raster pixels were downloaded and persistence was only a temporary-directory probe. This proves that the GitHub Actions secrets for this probe are absent in that run; it does not prove that Railway's separate CLMS secrets are invalid. It also confirms that the catalogue's latest product was outside the production connector's 14-day window.


## Bounded historical backfill and freshness semantics — 2026-12-19

The connector prefers acquisitions within 14 days. When the catalogue contains no such acquisitions, it may attempt a bounded backfill from the preceding 90 days (maximum three dates). Backfilled assets are explicitly reported as `STALE_DATA` or `STALE_DEGRADED`; they are never reported as current `ONLINE` data. If the catalogue has no candidate in the 90-day window, the status is `NO_RECENT_PRODUCTS`. If candidate products exist but no raster can be read, the status is `UNAVAILABLE`.

The 2026-12-19 public catalogue probe found the latest acquisition on 2026-10-02, 78 days before the probe, with two candidate S3 objects. This makes the bounded backfill eligible to attempt a real raster read. It does not prove that Railway's S3 credentials are accepted or that any raster has been persisted. A successful result still requires a downloaded GeoTIFF, sidecar SHA-256 match, PostgreSQL snapshot, and checksum recovery after restart/deployment.
