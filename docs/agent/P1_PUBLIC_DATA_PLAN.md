# P1 — Public-data substitution plan and evidence contract

**Status at creation:** source discovery performed; no source is yet marked ACTIVE. This document distinguishes public availability from legal permission, technical access and scientific suitability.

## 1. Product decision

P1 will replace unavailable Aramón-private inputs with the strongest publicly accessible sources found for Formigal, Panticosa and the Anayet sector. Every substitute must retain its actual owner, spatial support, temporal support, method, licence, timestamp, quality and uncertainty. A public source is never relabelled as Aramón internal data.

The initial public-source set is:
- AEMET: weather observations, mountain past products, nivological bulletins and historical climatology. Its public mountain products explicitly report snow observations at Formigal Sarrios (1800 m) and Panticosa Petrosos (1850 m), among other Nivomet and automatic stations.
- Aramón public historical snow-report PDFs: dated sector-level snow-depth ranges, snow quality, weather by elevation, piste/lift states and access status. One 26-12-2015 report has been parsed and exposed as a historical snapshot. The report is explicitly titled 'PARTE DE NIEVE INTERNO FORMIGAL'; public accessibility is not a commercial reuse licence. Archive completeness and rights remain to be audited.
- CHE/MITECO ERHIN: public Shapefile/GML and WMS for the national snow-stake and telenivometer networks plus snow-sub-basin boundaries. The GIS download is explicitly free to reuse with MITECO attribution; catalogue updated 02/03/2022. ERHIN has 113 snow stakes and 11 telenivometers in the Pyrenees (out of 281 stakes and 16 telenivometers across the national network), with field measurements since the late 1980s. Official material references the Izas experimental catchment and Canal Roya measurement campaigns. The Gállego sub-basin (Búbal/Sabiñánigo) is covered by weekly basin reports. ASTER/VAFN outputs remain modelled SWE, not direct piste snow depth.
- Copernicus CLMS HR-WSI: fractional snow cover (FSC 20 m), gap-filled fractional snow cover (GFSC 60 m), wet/dry snow (WDS 60 m), SAR wet snow (SWS 60 m), phenology and cloud-quality products; historical coverage from September 2016. These are satellite classifications/cover fractions, not depth or SWE. The CSV metadata catalogue is discoverable at `GET /api/v1/satellite/clms/hr-wsi/catalogue-files`; it lists public index files and SHA-256 values, while raster downloads remain gated by CDSE account/token credentials.
- ICEARAGON/IGEAR official WCS/WMS/ATOM discovery is available on demand at `GET /api/v1/geospatial/icearagon/services`. It reads WCS GetCapabilities for MDT 5 m/20 m and aspect/slope, WMS current/historical orthophoto layers, and the ATOM download catalogue for terrain/LiDAR/orthophoto. This is metadata discovery only; it does not claim that a DEM, LAS/LAZ or orthophoto payload has been downloaded.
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
- Added a robots-gated GML INSPIRE ingestion endpoint for the four official ERHIN inventories (snow stakes, telenivometers, snow sub-basins and Pyrenean glaciers): `GET /api/v1/geospatial/erhin/inventory`. It validates ZIP/XML, records SHA-256, feature properties and native CRS; no reprojection or assignment to pistes is inferred. Live GML download and feature counts remain unverified until the endpoint is run against MITECO. Request or retrieve historical time series where publicly exposed; network geometry is not itself a measurement time series. Keep campaign depth/density measurements separate from ASTER/VAFN SWE estimates.
- Add source-level deduplication, units, temporal normalization and human-review queue for low-confidence PDF OCR.

### P1-C — Official terrain and map
- The API now provides on-demand CNIG MDT05 WCS retrieval and raster QA for caller-supplied EPSG:25830 UTM bounding boxes (max 5 km per side / 1,000,000 cells). Validate actual coverage, CRS, vertical datum, NoData and source epoch. Retrieve MDT02/MDT50cm COG tiles for the target sheets after tile coverage checks. In parallel discover ICEARAGON datasets covering Formigal/Panticosa and capture dataset-specific terms for LiDAR/orthophoto.
- Validate horizontal CRS, vertical datum, NoData, acquisition epoch, resolution and checksums.
- Capture the Aramón official piste map version and inspect whether it is georeferenced.
- Keep OSM as community geometry; do not silently substitute it for official piste lines.
- No individual piste geometry is labelled official until source identity and georeferencing are independently checked.

### P1-D — Satellite snow state
- Integrate CLMS HR-WSI products (FSC, GFSC, SWS/WDS as available) through supported catalogue/download mechanisms.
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
- ICEARAGON download portal (ATOM/WFS/WCS): https://icearagon.aragon.es/descargas.jsp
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


## MITECO / ERHIN official GIS and multi-season weekly archive

- `GET /api/v1/geospatial/erhin/layers` reads the official MITECO WMS capabilities for ERHIN snow stakes, telenivometers and snow sub-basins. The map adds only layers actually advertised by the live WMS response. The published network inventory is dated 2022-03-02 and is not a live snow-depth feed.
- `GET /api/v1/observations/erhin/ebro-weekly?max_reports=300` discovers the up to 300 official weekly ZIP/PDF archives across all public season pages; use `max_reports=300` to traverse the public season index (2018–2019 through 2025–2026). ZIPs are inspected in memory and only PDF members with validated Ebro sub-basin sections are retained. The API preserves hydrological season, archive URL, PDF member, report date, basin, parsed values, SHA-256 and per-archive status. Scanned/image-only PDFs remain unparsed; OCR is not attempted.
- The report parser extracts snowline elevation, snow-covered area, mean water equivalent and VAFN only when present in the PDF text. Missing values remain null; numeric zero remains zero.
- VAFN, snow-covered area and equivalent water height are basin-scale ASTER hydrological model outputs, not direct measurements and not piste-level snow depth or SWE.
- MITECO ERHIN cartography is recorded as reusable with attribution under the official statement. Report-specific reuse rights remain unverified; no commercial redistribution or extraction is activated until the applicable terms are checked.
- The WMS inventory and weekly reports do not authenticate a station's live telemetry. The SAIH live observation adapter remains a separate source and can return unavailable without substituting historical data.


## Copernicus CLMS HR-WSI metadata catalogue

- `GET /api/v1/satellite/clms/hr-wsi/catalogue` queries the public Copernicus Data Space OData catalogue by WGS84 bounding box, date range and product family (FSC, GFSC, SWS, WDS, SPS2, SPS1S2, CC).
- The adapter follows only pagination links on the official catalogue host, caps pages/results, validates date/bbox inputs, caches metadata and reports query completeness.
- The endpoint returns product-tile metadata and provenance only. It does not download or process raster payloads; that step requires an owner-provided CDSE account/token and remains `LISTA_SIN_CLAVE`.
- FSC/GFSC represent fractional snow cover; SWS/WDS are satellite snow-state classifications; SPS products are annual snow phenology; 5 km SWE is regional context only. None is piste-level snow depth or a direct field measurement.
- Copernicus product terms and attribution must be snapshotted for the exact product/version before commercial activation.


## Historical ERHIN publications beyond weekly archives

- The official MITECO publications catalogue lists a Pirineos VAFN campaign chart covering 1987–2021. It is a regional aggregate in hm³, presented as a chart rather than a machine-readable table. The dashboard links the original PDF; no numerical series is digitized from visual bars.
- The same catalogue lists weekly ERHIN reports for 2011–2014 through the legacy MITECO publication portal. The portal is registered as discovered, but its direct report files are not yet resolved and are not included in the parsed time series.
- The public catalogue also lists snow-persistence maps and remote-sensing reports for 2018–2021, VAFN calculation methodology based on field-measured depth and density, and other historical ERHIN documentation. These remain source-linked references until each file is individually inventoried and its reuse terms reviewed.


### Official MITECO ERHIN GIS downloads

The MITECO cartography catalogue exposes eight public ZIP downloads: SHP and GML INSPIRE for snow stakes, telenivometers, snow sub-basins and Spanish Pyrenees glaciers. The WMS service catalogue now includes all four corresponding layers. MITECO states the cartography is free to use with attribution; the inventory scale is 1:25,000 and its last published update is 02/03/2022. These are static network geometries, not live snow measurements.


## ERHIN long historical record and programme compendium

The official ERHIN programme page describes a four-decade snow and glacier monitoring programme and points to its Geoportal, reports and historical results. The P1 registry now includes:
- The 1984–2008 ERHIN technical compendium, with field campaigns, methodology and historical snow/glacier studies.
- The 31/03/2010 ASTER total snow-resource report.
- The 1987–2021 Pyrenees VAFN historical chart.
- Weekly report archives from 2018–2019 through 2025–2026.
- The 2011–2014 weekly archive portal, whose direct report files remain unresolved.

The compendium and 2010/VAFN PDFs are linked as source documents, not silently digitized. Any table extraction requires page-level validation; graph values are not transcribed as exact measurements. ASTER model output, field observations, glacier records and GIS geometry remain separate provenance classes.


## AEMET historical climatology (key-gated)
- Public mountain bulletin remains available without an API key and reports fresh-snow accumulation over the previous 24 hours at explicitly named stations.
- The AEMET OpenData API exposes an official station inventory and daily climatological history. The integration is implemented at `GET /api/v1/observations/aemet/stations` and `GET /api/v1/observations/aemet/climatology/daily`.
- Activation requires the owner-provided `AEMET_OPEN_DATA_API_KEY`; no key is created or assumed by the agent. Until configured, endpoints return `LISTA_SIN_CLAVE`.
- Station IDs must first be resolved from the official AEMET inventory. No assumption is made that Formigal-Sarrios or Panticosa-Petrosos has a climatological EMA identifier.
- Daily climatology is meteorological context only. It is not snow depth, snow-water equivalent, or piste condition.


## ERHIN national VAFN table (2011–2013)
- Added the exact VAFN snapshots from the official PAE 2012 report, printed page 60, for 2011-06-30, 2012-06-02 and 2013-04-07.
- The table is a national aggregate across the Pyrenees, Cantabrian Mountains, Central System and Sierra Nevada. It is not a Pyrenees-only or Gállego series and is not spatially downscaled.
- Values are transcribed from the published table; no graph digitization or interpolation is performed.
- Exposed at `GET /api/v1/observations/erhin/national-vafn` and shown separately from Gállego field measurements and basin-scale ASTER reports.


## Addendum — public snow observations discovered (15-12-2026)

- SAIH Ebro N003 Canal Roya: UTM30 708659.6 / 4740540.9 / 1971 m; snow depth and SWE, plus temperature/pressure.
- SAIH Ebro N004 Bachimaña: UTM30 727281.8 / 4741345.0 / 2220 m; snow depth and SWE, plus temperature/pressure.
- SAIH provides daily/monthly/yearly historical statistics and 15-minute data for the last 365 days. Real-time observations are provisional until reviewed/approved.
- ERHIN 2013/14 dataset in repository: 44 records, 22 sites, two dates; 38 MEASURED and 6 UNREAD; no coordinates in the tabular source.
- Aramón public report has per-piste operational status labels but sector-aggregated snow depth; it is not per-piste snow depth ground truth.
