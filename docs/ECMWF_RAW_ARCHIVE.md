# ECMWF Open Data raw archive and NWP persistence

## Acquisition

The ingestion scheduler tries the configured official ECMWF Open Data mirrors
in order:

`ECMWF_OPEN_DATA_MIRRORS=google,aws,azure,ecmwf`

Supported values are `google`, `aws`, `azure`, and `ecmwf`. The first
mirror that returns a complete, common-cycle IFS/AIFS/IFS-ENS bundle and passes
raw-file verification is selected. Partial files from a failed mirror attempt
are removed before trying the next mirror. The selected transport mirror is
recorded in each NWP run and the raw-file manifest.

A successful provider download is not a successful ingestion. Each GRIB file
and JSON sidecar must exist, match its recorded byte length and SHA-256, and
identify the same transport mirror before the bundle is sent to
`persist_nwp_forecast_bundle`. PostgreSQL persistence must then confirm the
expected run and forecast-value counts.

## Persistent storage

Use the shared Railway volume mount `/var/lib/nieve-raster`:

- Raw ECMWF GRIB files and sidecars: `/var/lib/nieve-raster/ecmwf/raw`
- CLMS raster windows: `/var/lib/nieve-raster/clms`

Required environment:

- `ECMWF_RAW_ARCHIVE_MOUNT=/var/lib/nieve-raster`
- `ECMWF_RAW_ARCHIVE_DIR=/var/lib/nieve-raster/ecmwf/raw`
- `ECMWF_RAW_ARCHIVE_RETENTION_DAYS=5`
- `ECMWF_OPEN_DATA_MIRRORS=google,aws,azure,ecmwf`

The scheduler refuses to download if the configured mount is not an actual
mounted filesystem or if the archive directory is outside it. The default
five-day retention is configurable from 1 to 90 days. Pruning only removes
files with a valid NIEVE ECMWF sidecar and an expired retrieval timestamp;
unknown or malformed files are retained for inspection. This retention applies
to raw GRIB copies only. Forecast rows persisted in the NWP tables are not
deleted by this process.

## Scientific boundaries

The archive provides reproducible source files and transport provenance. It
does not establish forecast skill, bias correction, calibration, snow depth,
SWE, or piste-opening probabilities. Those require independent observations
and separate temporal/spatial validation.
