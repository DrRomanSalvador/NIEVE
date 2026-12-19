# ERHIN historical acquisition, 2026-12-17

Tool: `python -m app.erhin_acquisition <manifest> <raw_dir>` (backend/app/erhin_acquisition.py).
Robots fail-closed, Crawl-delay 10 s honoured, 60 MB per-file cap, raw bytes stored content-addressed under `artifacts/` (git-ignored, not redistributed).

## Result (data/erhin_acquisition_manifest.json)
| Item | N |
|---|---|
| Catalogue pages acquired (incl. publications page, 117037 B) | 17 |
| Documents acquired | 188 (2,237,577,956 bytes incl. pages; 191 unique SHA-256) |
| Class DERIVED_REPORT / MODEL_OUTPUT / DOCUMENTATION / CARTOGRAPHIC_INVENTORY / UNCLASSIFIED | 141 / 15 / 7 / 5 / 20 |
| Parse status: text layer / graphic-only / archive listed | 28 / 14 / 146 |
| Blocked: gis.miteco.gob.es (GML/SHP and layer info PDFs; robots.txt unreachable, RemoteProtocolError, fail-closed) | 12 |
| Not attempted: weekly ZIPs 2019-11-19..2020-06 (cap of 200 documents) | 26 |

## Not done
- No numeric extraction from the newly acquired documents. The VAFN series PDFs by cordillera (Pirineos 1987-2021, Cantábrico 1990-2021, Sierra Nevada, Sistema Central) are image-only charts; OCR/digitisation not performed.
- Weekly report ZIP members are listed, not parsed; only existing parsers (4 Ebro basins) extract values.
- Pole and telenivometer GIS layers (gis.miteco.gob.es) not acquired. No coordinates inferred for field campaigns.
- Pole density/thickness campaign tables, telenivometer series, compendium 1984-2008: no downloadable dataset found among the linked pages; `Libro ERHIN` is existing-parser scope.
- PostgreSQL/PostGIS persistence and migration NOT created: no isolated DB upgrade/rollback test run. No production access.
- API/UI unchanged. README and issue #99 not updated (this run could not edit issues).
