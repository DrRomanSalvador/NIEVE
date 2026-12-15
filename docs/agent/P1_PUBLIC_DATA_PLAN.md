# P1 — Public-data substitution plan and evidence contract

**Status at creation:** source discovery performed; no source is yet marked ACTIVE. This document distinguishes public availability from legal permission, technical access and scientific suitability.

## 1. Product decision

P1 will replace unavailable Aramón-private inputs with the strongest publicly accessible sources found for Formigal, Panticosa and the Anayet sector. Every substitute must retain its actual owner, spatial support, temporal support, method, licence, timestamp, quality and uncertainty. A public source is never relabelled as Aramón internal data.

The initial public-source set is:
- AEMET: weather observations, mountain past products, nivological bulletins and historical climatology. Its public mountain products explicitly report snow observations at Formigal Sarrios (1800 m) and Panticosa Petrosos (1850 m), among other Nivomet and automatic stations.
- Aramón public historical snow-report PDFs: dated sector-level snow-depth ranges, snow quality, weather by elevation, piste/lift states and access status. One 26-12-2015 report has been parsed and exposed as a historical snapshot. The report is explicitly titled 'PARTE DE NIEVE INTERNO FORMIGAL'; public accessibility is not a commercial reuse licence. Archive completeness and rights remain to be audited.
- CHE/MITECO ERHIN: public Shapefile/GML and WMS for the national snow-stake and telenivometer networks plus snow-sub-basin boundaries. The GIS download is explicitly free to reuse with MITECO attribution; catalogue updated 02/03/2022. ERHIN has 113 snow stakes and 11 telenivometers in the Pyrenees (out of 281 stakes and 16 telenivometers across the national network), with field measurements since the late 1980s. Official material references the Izas experimental catchment and Canal Roya measurement campaigns. The Gállego sub-basin (Búbal/Sabiñánigo) is covered by weekly basin reports. ASTER/VAFN outputs remain modelled SWE, not direct piste snow depth.
- Copernicus CLMS HR-WSI: fractional snow cover, wet/dry snow and SAR wet snow products; historical coverage from 2016. These are satellite classifications/cover fractions, not depth or SWE.
- CNIG/IGN: official MDT05 5 m first coverage (2008-2015) through public WCS coverage `Elevacion25830_5` in EPSG:25830; CC BY 4.0. Newer MDT02 2 m (2015-2021) and MDT50cm 0.5 m (2022-2025) COG products are also public, but tile coverage must be checked. Heights are orthometric; geoid model metadata must be confirmed. ICEARAGON/IGEAR additionally exposes official regional MDT 5 m, LiDAR, orthophoto and cartography through ATOM/WFS/WCS.
- SAIH Ebro: public telenivometer pages for N003 Canal Roya and N004 Bachimaña expose snow depth, snow-water equivalent, temperature, pressure, station metadata and statistical summaries. Their reported coordinates are UTM zone 30, but the station pages do not state the datum/EPSG code; the implementation preserves raw coordinates and does not transform or map them until the CRS is verified. Historical raw time-series download remains unverified.
- Aramón official resort map: public map and technical sheet as an inventory/reference source; public access does not prove a reusable georeferenced GIS licence.
- Infonieve: secondary historical opening/report archive; snowfall totals may be forecast/model-derived and must not be stored as observed snowfall.

The machine-readable catalogue is `data/SOURCES_REGISTRY.yaml`.

## 2. Evidence classes and substitution rules

| Class | Meaning | Permitted use |
|---|---|---|
| `MEASURED_STATION` | Instrument measurement at a named station | Station point/time only; no automatic piste extrapolation |
| `MEASURED_FIELD_CAMPAIGN` | Field snow course / sampled location with method | Sample location/date and campaign support only |
| `OPERATOR_PUBLIC_REPORT` | Dated operator report, often sector aggregation | Historical sector-level record; not current state |
| `SATELLITE_CLASSIFICATION` | Product-derived cover or snow-state class | Pixel footprint and product resolution only |
| `OFFICIAL_TERRAIN` | DEM/LiDAR/orthophoto from official mapping agency | Terrain geometry/elevation; never snow surface |
| `HYDROLOGICAL_MODEL` | Modelled basin SWE or runoff | Catchment context, clearly modelled |
| `SECONDARY_ARCHIVE` | Third-party transcription/aggregation | Cross-check and discovery; not primary truth |
| `WEATHER_OBSERVATION` | Meteorological station observation | Station support only |
| `WEATHER_FORECAST` | Numerical/weather forecast | Forecast, never observation |

Rules:
1. Preserve original raw payload or immutable source artifact where the licence permits; otherwise preserve a cryptographic digest, URL, retrieval time and extracted fields only.
2. Every normalized record includes `source_id`, `source_owner`, `source_url`, `retrieved_at_utc`, `valid_time_utc`, `spatial_support`, `measurement_or_model`, `units`, `quality_flag`, `licence_status`, `parser_version`, `raw_sha256`.
3. Never fill missing snow depth with zero; zero is valid only when explicitly reported.
4. Never assign station depth, sector range, basin SWE or satellite snow cover to a piste as a measurement.
5. No fusion of sources with incompatible support until a declared transformation and independent validation exist.
6. No source becomes ACTIVE until licence/attribution, stable endpoint, schema, cadence, data quality and value gates pass.
7. Public availability does not imply permission for bulk scraping, redistribution or commercial reuse.
8. No credentials, account creation, acceptance of terms or paywall/captcha bypass. AEMET API key is an owner action and must be stored as a Railway/GitHub secret, never committed.

## 3. P1 implementation workstreams

### P1-A — Source registry and governance
- Validate the registry schema and status transitions.
- Record product-specific legal terms and their SHA-256 snapshots.
- Implement source health, last-success time, data age, latency, coverage and circuit breaker.
- Publish source catalogue with provenance and limitations.

### P1-B — Historical snow observations
- A first public Aramón historical report (26-12-2015) is parsed into six sector snow-depth ranges, snow quality and a dated operating snapshot through `GET /api/v1/observations/aramon/public-history/2015-12-26`. The archive is not yet enumerated; no historical completeness is claimed. The PDF is labelled internal by Aramón and commercial reuse rights are not established, so this feed remains legally gated.
- Extract dated sector snow-depth min/max, snow quality, elevation weather, piste/lift state and access status.
- Extract AEMET Formigal Sarrios and Panticosa Petrosos observations and mountain bulletins.
- Download and inspect ERHIN stake/telenivometer Shapefile or GML and snow-sub-basin polygons; verify coordinate system and identify the Izas/Canal Roya stations. Request or retrieve historical time series where publicly exposed; network geometry is not itself a measurement time series. Keep campaign depth/density measurements separate from ASTER/VAFN SWE estimates.
- Add source-level deduplication, units, temporal normalization and human-review queue for low-confidence PDF OCR.

### P1-C — Official terrain and map
- The API now provides on-demand CNIG MDT05 WCS retrieval and raster QA for caller-supplied EPSG:25830 UTM bounding boxes (max 5 km per side / 1,000,000 cells). Validate actual coverage, CRS, vertical datum, NoData and source epoch. Retrieve MDT02/MDT50cm COG tiles for the target sheets after tile coverage checks. In parallel discover ICEARAGON datasets covering Formigal/Panticosa and capture dataset-specific terms for LiDAR/orthophoto.
- Validate horizontal CRS, vertical datum, NoData, acquisition epoch, resolution and checksums.
- Capture the Aramón official piste map version and inspect whether it is georeferenced.
- Keep OSM as community geometry; do not silently substitute it for official piste lines.
- ICEARAGON official raster-service discovery is exposed at `GET /api/v1/geospatial/icearagon/services`. It reads WCS GetCapabilities for MDT 5 m/20 m, aspect/slope 20 m; WMS current/historical orthophoto layers; and the official ATOM download catalogue for terrain/LiDAR/orthophoto datasets. It is catalogue discovery only: no LAS/LAZ, DEM or orthophoto payload is downloaded by this endpoint.
- Official service references: WCS `https://icearagon.aragon.es/arcgis/services/AragonReferencia/mde/MapServer/WCSServer`; ATOM `https://icearagon.aragon.es/atom/ICEARAGON.aragon.es.xml`; current orthophoto WMS `https://icearagon.aragon.es/AragonFoto`; historical orthophoto WMS `https://icearagon.aragon.es/AragonFotos`. The WCS service description confirms 5 m/20 m terrain and 20 m aspect/slope layers.
- ICEARAGON WFS GetCapabilities discovery is exposed at `GET /api/v1/geospatial/icearagon/wfs/catalogue`. It lists public feature types and flags ski-related names only as candidates; no layer is called official piste GIS until its schema, geometries, CRS and licence are verified.
- No individual piste geometry is labelled official until source identity and georeferencing are independently checked.

### P1-D — Satellite snow state
- Integrate CLMS HR-WSI products (FSC, GFSC, SWS/WDS as available) through supported catalogue/download mechanisms.
- Implemented read-only CDSE OData metadata discovery at `GET /api/v1/satellite/clms/hr-wsi/catalogue` for FSC, GFSC, SWS, WDS, SPS2, SPS1S2 and cloud classification (2016 onward), filtered by WGS84 bounding box and date range. It reports pagination completeness and product-tile provenance; it does not download rasters. Raster download requires an owner-provided CDSE account/token and remains `LISTA_SIN_CLAVE`.
- Implemented unauthenticated CLMS CSV catalogue index discovery at `GET /api/v1/satellite/clms/hr-wsi/catalogue-files`. The official index files expose product UUID/name, dates, size, checksums, S3 paths and footprint WKT; the adapter only lists index metadata. Raster download still requires an owner-provided CDSE account/token or S3 keys.
- Store product version, acquisition time, processing time, cloud/terrain masks, pixel size and product class.
- Display snow-cover fraction/state separately from snow depth, SWE and piste condition.
- Pin processing versions and mark the 2024–2025 methodology change and 2016–2025 archive reprocessing.

### P1-E — Weather and hydrological context
- Integrate AEMET station and mountain products; AEMET API key is required for API endpoints.
- Integrate the public SAIH N003 Canal Roya and N004 Bachimaña station inventory. Verify datum and inspect graph payloads/exports before ingesting time series; do not infer missing values or claim historical raw-series access from summary tables.
- Add forecast-vs-observation verification by station and valid time.
- Do not claim station representativeness for pistes without validated downscaling.

### P1-F — Backtest and model evaluation
- Build chronological, leakage-free dataset splits by season/year.
- Separate station, sector, basin and satellite product support.
- Evaluate missingness, bias, MAE/RMSE for continuous observations, Brier/reliability for categorical/probabilistic events, and calibration only where labels and sample size support it.
- Do not claim a calibrated P10/P50/P90 until empirical coverage and reliability are measured out of sample.
- Existing physical thresholds and canonical SHA-256 contract remain unchanged unless separately authorized and scientifically justified.

## 4. P1 release gates

P1 is not complete until:
- [ ] Source registry schema and legal-state transitions pass tests.
- [ ] At least one real AEMET public product and one independent snow-data source are ingested with exact raw provenance.
- [ ] Aramón public archive coverage is enumerated and its legal reuse status is documented; if rights are unclear, only permitted access patterns are used.
- [ ] ERHIN field measurements and ASTER model outputs are separated.
- [ ] ICEARAGON terrain product metadata and terms are verified; at least one real DEM/orthophoto product is downloaded and QA-tested before use.
- [ ] CLMS snow products are ingested and displayed only as satellite snow-state/cover.
- [ ] All source adapters have fixture tests, schema tests, retry/backoff, rate limits, checksum, cache and fail-closed behavior.
- [ ] Backtest uses actual public observations and chronological holdout; no synthetic fixtures count as validation.
- [ ] API/UI expose provenance, source age, resolution, licence, quality and uncertainty.
- [ ] CI, security, license and claim lint pass; deployment SHA and production readiness are checked after deployment.
- [ ] No production database writes are used for tests; schema changes require versioned migration, backup plan and safe rollback.

## 5. Explicitly unavailable from public sources

Public sources do not establish Aramón's internal SCADA telemetry, snowmaking plant capacity and operating logs, water/energy costs, machine GPS tracks, snow groomer compaction/quality measurements, staff/shift rosters, maintenance incidents, sales/demand/CRM, financial margins, insurer terms, evacuation plans, access-control or safety systems. P1 will expose connector contracts and data-import templates for these inputs, but will not fabricate them.

## 6. Source evidence reviewed

- AEMET OpenData and its reuse framework: https://www.aemet.es/es/datos_abiertos/AEMET_OpenData and https://www.aemet.es/es/datos_abiertos/
- AEMET mountain past bulletin and observed snow depths at Formigal Sarrios / Panticosa Petrosos: https://www.aemet.es/es/eltiempo/prediccion/montana?p=arn1&w=2
- Public Aramón historic report PDF, dated 26-12-2015, with sector thickness ranges and piste/lift states: https://partesnieve.aramon.com/Ficheros/ARAMON-FORMIGAL/Historico/23108/20151226071450527.pdf
- CHE/MITECO ERHIN field campaigns and snow-resource data: https://www.miteco.gob.es/es/cartografia-y-sig/ide/descargas/agua/programa-erhin.html and https://www.miteco.gob.es/es/agua/temas/evaluacion-de-los-recursos-hidricos/erhin/medicion-seguimiento-manto-nival.html and https://spesaingenieria.com/wp-content/uploads/2023/05/MODELO_ASTER_Manual_Usuario_2023.pdf and https://www.miteco.gob.es/es/agua/temas/evaluacion-de-los-recursos-hidricos/erhin/datos-interes.html
- Copernicus CLMS snow products and archive: https://documentation.dataspace.copernicus.eu/Data/CopernicusServices/CLMS.html
- ICEARAGON download portal (ATOM/WFS/WCS): https://icearagon.aragon.es/portal/descargas.jsp
- MITECO ERHIN official GIS: snow-stake and telenivometer Shapefile/GML, WMS and free reuse with attribution: https://www.miteco.gob.es/es/cartografia-y-sig/ide/descargas/agua/programa-erhin.html
- SAIH Ebro N003 Canal Roya: current station values and monthly/annual summary statistics; 15-minute chart archive for the last 365 days requires a free account for export: https://www.saihebro.com/datos/graficas
- SAIH Ebro N004 Bachimaña: current station values and monthly/annual summary statistics; 15-minute chart archive for the last 365 days requires a free account for export: https://www.saihebro.com/datos/graficas
- Digitized ERHIN Ebro field reports (2013-2014): https://www.mapa.gob.es/ministerio/pags/Biblioteca/Revistas/pdf_IMC/IMCG_2014_1Ebro.pdf and https://www.mapa.gob.es/ministerio/pags/Biblioteca/Revistas/pdf_IMC/IMCG_2014_2Ebro.pdf
- CNIG/IGN MDT05 5 m terrain model, WCS and CC BY 4.0: https://datos.gob.es/es/catalogo/e00125901-spaignmdt05
- CNIG/IGN MDT02 2 m (2015-2021) and MDT50cm 0.5 m (2022-2025) products: https://centrodedescargas.cnig.es/CentroDescargas/modelos-digitales-elevaciones
- IGEAR terrain product inventory (5 m MDT and LiDAR epochs): https://www.aragon.es/documents/d/guest/pigar_2025_2028
- SAIH Ebro public and historical data service: https://saihebro.es/datos/
- Aramón public piste map and technical sheet: https://www.aramon.com/formigal-panticosa/conoce-la-estacion-formigal-panticosa.html?cat=38
- Infonieve secondary archive: https://www.infonieve.es/estacion-esqui/formigal-panticosa/historico-nieve/

All URLs above were discoverable on 2026-12-15. The presence of a URL is not proof of licence clearance, full historical coverage or successful automated ingestion.

- MITECO ERHIN official GIS: snow-stake and telenivometer vector networks plus snow-subbasin polygons through WMS and SHP/GML; MITECO states free reuse with attribution. Cartographic inventory updated 02/03/2022; it is not a live snow-depth feed: https://www.miteco.gob.es/es/cartografia-y-sig/ide/descargas/agua/programa-erhin.html
- The map now exposes the MITECO ERHIN WMS layers advertised by the live GetCapabilities response (snow stakes, telenivometers and snow sub-basins) as optional overlays. They are a 2022 cartographic network inventory, not live station telemetry or snow-depth values.
- MITECO ERHIN field-network description: 281 snow stakes total (113 in the Pyrenees) and 16 telenivometers total (11 in the Pyrenees); network inventory and operational measurements are distinct: https://www.miteco.gob.es/es/agua/temas/evaluacion-de-los-recursos-hidricos/erhin/medicion-seguimiento-manto-nival.html
- MITECO / CHE Ebro weekly ERHIN archive: the official index lists hydrological seasons 2018–2019 through 2025–2026. `GET /api/v1/observations/erhin/ebro-weekly?max_reports=21` parses the latest 21 ZIP/PDF archives; `max_reports=300` traverses the public season index. ZIP members are parsed in memory and only Ebro basin summaries are retained. ASTER/VAFN values remain provisional basin-scale model outputs, not field measurements or piste-level snow depth: https://www.miteco.gob.es/es/agua/temas/evaluacion-de-los-recursos-hidricos/erhin/datos-interes.html

- MITECO ERHIN seasonal archive 2018–2019 through 2025–2026: the official index links year pages containing direct PDFs and ZIP bundles; the parser scans all discovered seasons, respects robots.txt, processes PDF members in memory, and preserves archive/PDF SHA-256. API: `GET /api/v1/observations/erhin/historical-archive?max_reports=300`. Older 2018–19 ZIPs use a legacy path and are included. Scanned or structurally different reports remain REVIEW_REQUIRED/UNPARSED.
- MITECO ERHIN Pyrenees VAFN 1987–2021: official historical graph of seasonal campaign measurements. It is a chart, not a numeric table; values have not been digitized or inferred from bar heights: https://www.miteco.gob.es/content/dam/miteco/es/agua/publicaciones/vafn-pirineos-serie-1987-2021_tcm30-540622.pdf
- Perfil Ambiental de España 2012, p. 60: exact national ERHIN VAFN snapshots for 30/06/2011 (0.3 hm³), 02/06/2012 (32.8 hm³) and 07/04/2013 (2,654.3 hm³), with modelled area and accumulated contributions. These are national totals across four mountain systems, not Pyrenees-only or piste-level values: https://www.miteco.gob.es/content/dam/miteco/es/calidad-y-evaluacion-ambiental/publicaciones/PAE_2012_completo_baja_tcm30-185199.pdf#page=60
- MITECO ERHIN 1984–2008 technical compendium: https://www.miteco.gob.es/content/dam/miteco/es/agua/temas/evaluacion-de-los-recursos-hidricos/Libro%20ERHIN_tcm30-215000.pdf
- MITECO ERHIN ASTER total snow-resource report dated 31/03/2010: https://www.miteco.gob.es/content/dam/miteco/es/agua/temas/evaluacion-de-los-recursos-hidricos/Informe_de_recursos_nivales_totales_31-03-2010_tcm30-215194.pdf
- MITECO legacy weekly-report portal for 2011–2014: https://origin.miteco.gob.es/app/publicaciones/rev_numero.asp?codrevista=ERNE. Registered as discovered only; direct report files remain unresolved and are not included in the parsed time series.
- MITECO official ERHIN GIS exposes eight ZIP links (SHP and GML INSPIRE) for snow stakes, telenivometers, snow sub-basins and Pyrenean glaciers; cartographic scale 1:25,000, inventory updated 02/03/2022. These are static geometries, not live measurements.

- ICEARAGON official raster catalogue: WCS terrain coverages (MDT 5 m/20 m, aspect and slope), current/historical orthophoto WMS and ATOM download metadata. Read-only endpoint: `GET /api/v1/geospatial/icearagon/services`. Capabilities/catalogue metadata only; no raster, orthophoto or LAS/LAZ payload is downloaded. Terrain is not snow-surface elevation; validate epoch, CRS, vertical datum and dataset licence before use.
