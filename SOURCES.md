# NIEVE — source and commercial-use register
Review date: 2026-12-19. Conservative engineering classification; not a legal opinion.

| Source | Variable | Coverage | Refresh | Licence / commercial use | Attribution | Fallback | Status |
|---|---|---|---|---|---|---|---|
| AEMET OpenData, only free products in BOE Annex II | Current observations; mountain forecast; nivological bulletin | Spain; product/station/area dependent | Product-specific | BOE-A-2016-111 separates free Annex II products from priced Annex IA products. AEMET retains IP; clause 8 requires logo and channel-specific legal notices. Commercial redistribution is not blanket-authorised for every API product. Use only a verified Annex-II product after checking its legal notice. | AEMET logo and source attribution | ECMWF Open Data only for semantically equivalent forecast variables; else unavailable | SOLO_ATRIBUCION |
| ERA5-Land (CDS) | Historical/reanalysis temperature, precipitation, snow depth, snowfall, snow cover | Global, hourly, 1950-present, approx. 9 km native grid | Daily; reanalysis, not live | Dataset entry specifies CC-BY 4.0; DOI 10.24381/cds.e2161bac. Commercial reuse permitted subject to licence and CDS terms; registration required for download. | ECMWF/Copernicus C3S, CC-BY 4.0, DOI | CERRA where variable/period overlaps | OK_COMERCIAL |
| CERRA / CERRA-Land (CDS) | Historical regional reanalysis; variables depend on dataset entry | Europe, from 1984, sub-daily | Reanalysis publication cadence | CERRA-Land time-series entry specifies CC-BY 4.0; DOI 10.24381/e86fa03b. Commercial reuse subject to licence and CDS terms. Validate dataset/variables. | ECMWF/Copernicus C3S, CC-BY 4.0, DOI | ERA5-Land where variables overlap | OK_COMERCIAL |
| Copernicus CLMS | Snow-cover fraction and wet/dry snow-state classes; not piste depth | Product-specific European / Northern Hemisphere coverage | Satellite revisit and product release; latency/cloud/terrain masks | CLMS terms explicitly allow all purposes including commercial and redistribution. Product DOI and data citation still required. | “Generated using European Union's Copernicus Land Monitoring Service information”; add dataset DOI | Same-semantic licensed snow-state source; else unavailable | OK_COMERCIAL |
| MITECO ERHIN GIS / campaigns | Snow-stake inventory, telenivometer inventory, field depth/density where campaign records exist; basin/model output separately labelled | Pyrenees / Ebro; point, campaign and basin supports differ | Inventory/report/campaign-specific; no live cadence assumed | MITECO open-data portal says datasets are generally CC-BY 4.0 but each dataset page controls. Legacy ERHIN GIS/WMS and field reports have not all been matched to dataset-specific licence records. No commercial extraction until exact dataset licence is captured. | MITECO / ERHIN; dataset-specific | CLMS only for snow-cover variable; otherwise unavailable | BLOQUEADA |
| CHE-SAIH / CHE-ERHIN | Hydrological series, telenivometer measurements, basin-scale products | Ebro basin; station/basin dependent | Source-specific | Public access was identified, but no applicable commercial reuse licence for the SAIH series was verified. CHE framework discusses external users and agreements, not blanket commercial reuse. | CHEbro / Confederación Hidrográfica del Ebro | Separately licensed ERHIN only where semantics match; else unavailable | BLOQUEADA |
| Aramón reports | Piste/lift state, sector snow depth, daily reports | Formigal/Panticosa; report/sector support | Operator publication cadence | Publicly accessible reports; commercial reuse and bulk extraction permission not established. Link to official report only; no scrape, resale or republication without permission. | Aramón; link to original | No disponible / official link | BLOQUEADA |
| Open-Meteo Free API | Forecast/current model output | Global; model-dependent | Model-dependent; hourly output, not minute observations | Free API terms restrict service use to non-commercial purposes. CC-BY on underlying data does not override API service terms. Exclude from commercial runtime. | Open-Meteo and underlying model credits | AEMET free Annex-II or ECMWF Open Data, only after adapter validation | BLOQUEADA |
| Open-Meteo paid customer API | Same API products | Global; plan dependent | Model-dependent | Commercial licence only while subscription is active and customer endpoint/key are used. Not configured by this change. | Open-Meteo and model credits | Independently licensed source | OK_COMERCIAL (conditional paid subscription) |

## Rules
- Free/public access is not equivalent to commercial reuse permission.
- Dataset licence, hosted API terms, source code licence and derivative-product rights are distinct.
- Never merge reanalysis, forecast, satellite classification, operator report, model output and in-situ observation without explicit data-type labels.
- Missing data remain null / “no disponible”; never substitute zero.
- Commercial release stays blocked until two independent commercially permitted providers are integrated for the same product variable, fallback is tested, and source/freshness are displayed.
- BLOQUEADA sources must not be queried by commercial runtime. Link-out only where explicitly stated.

## Primary evidence
- AEMET BOE-A-2016-111: https://www.boe.es/diario_boe/txt.php?id=BOE-A-2016-111
- AEMET OpenData: https://opendata.aemet.es/dist/
- ERA5-Land: https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land
- ERA5-Land time-series: https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land-timeseries
- CERRA-Land: https://cds.climate.copernicus.eu/datasets/reanalysis-cerra-land-timeseries
- CLMS terms: https://land.copernicus.eu/en/faq/data-use-terms-and-conditions
- CLMS attribution: https://land.copernicus.eu/en/faq/data-use-terms-and-conditions/how-do-i-cite-clms-data
- MITECO licence FAQ: https://www.datosabiertos.miteco.gob.es/es/mas-informacion/preguntas-frecuentes.html
- CHEbro legal framework: https://www.chebro.es/eu/texto-articulado
- Open-Meteo Terms: https://open-meteo.com/en/terms
- Open-Meteo pricing: https://open-meteo.com/en/pricing

Unresolved: AEMET channel-specific legal note; ERHIN legacy GIS/field licences; CHE-SAIH series licence; Aramón permission; proof of any Open-Meteo paid subscription.


## AEMET OpenData API integration notes
The backend now exposes the following free OpenData products (API key obtained through AEMET's free registration):
- Conventional observations, all stations: `/api/observacion/convencional/todas`.
- Conventional observations, one IDEMA station: `/api/observacion/convencional/datos/estacion/{idema}`.
- Municipal daily forecast: `/api/prediccion/especifica/municipio/diaria/{municipio}`.
- Municipal hourly forecast: `/api/prediccion/especifica/municipio/horaria/{municipio}`.
- Official nivological forecast: `/api/prediccion/especifica/nivologica/{area}`.

NIEVe's routes return observations and forecasts as separate source-native products. Station values retain their timestamp, station identity and original payload; missing or trace values are null, not zero. Daily forecasts, narrative nivological bulletins and station observations are not converted into synthetic hourly forcing. The API client uses a 60-second cache and explicitly decodes the documented ISO-8859-15 payload encoding. API key variable: `AEMET_OPEN_DATA_API_KEY`; never store the key in source control or an artifact.

Operational endpoints:
- `/api/v1/observations/aemet/live` (optional `station_id`, `force_refresh`)
- `/api/v1/forecasts/aemet/municipal` (required `municipality_id`; optional `hourly`, `force_refresh`)
- `/api/v1/forecasts/aemet/nivological` (required `area`; optional `force_refresh`)

These routes are implemented in the feature branch only. No live request or production deployment has yet verified their operation. Commercial reuse must follow the exact product's AEMET legal notice, attribution and applicable free-product catalogue; the API key itself is free.


## Predictor station references
- Formigal, Sarrios: AEMET IDEMA 9445L; AEMET municipal forecast code 22204 (Sallent de Gállego). AEMET's official observation page identifies the station and its coordinates; the municipality forecast page lists Formigal, Sarrios as an associated observation station.
- Panticosa, Petrosos: AEMET IDEMA 9451F; AEMET municipal forecast code 22170 (Panticosa). AEMET's municipality forecast page lists Panticosa, Petrosos as a belonging observation station; the decimal station coordinates in code are sourced from the published station registry mirror and require comparison with the live AEMET inventory before treating them as definitive.
- AEMET municipal hourly forecasts are for the municipal capital and not piste-level forecasts. AEMET describes the hourly horizon as up to 48 hours; source-native local-time semantics must be normalized only with the official schema.
- ECMWF AIFS Single open data: CC BY 4.0 with attribution. Current adapter requests 0.25° nearest grid node, six-hour steps to 360 h. The selected nearest grid node is not a piste observation and no spatial interpolation is performed.
