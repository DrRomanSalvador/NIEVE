# Estado de ingesta oficial y fuentes públicas — 15-12-2026

## Estado de runtime
[VERIFICADO] Railway despliega main SHA dad9f3d2553083e56550948fe4fcb0a86343d7cf. W42 audit confirma /ready=ready, DATA_MODE=demo, PERSISTENCE_AUTO_INIT=false, INGESTION_SCHEDULER_ENABLED=false, ENABLE_GEOPROCESSING_API=false y commercial_forecast_configured=false. No hay scheduler ni forecast comercial activos en producción.

## Fuentes y estado

| Fuente | Datos disponibles/identificados | Estado de integración |
|---|---|---|
| AEMET BPA | Boletín nivológico del Pirineo Aragonés; estaciones Formigal-Sarrios y Panticosa-Petrosos | Consulta de boletín; histórico OpenData requiere clave y validación de esquema/unidades |
| SAIH Ebro N003 Canal Roya | Altura nieve, SWE, temperatura/presión; UTM 30 708659.6 / 4740540.9 / 1971 m | Ficha pública y resúmenes; recuperación de series completas pendiente. Realtime provisional |
| SAIH Ebro N004 Bachimaña | Altura nieve, SWE, temperatura/presión; UTM 30 727281.8 / 4741345.0 / 2220 m | Ficha pública y resúmenes; recuperación de series completas pendiente. Realtime provisional |
| ERHIN 2013/14 | 44 registros, 22 sitios, dos fechas; 38 MEASURED, 6 UNREAD | Dataset histórico versionado; tabla sin coordenadas. PR #108 añade join GIS exacto, pero probe obtuvo ROBOTS_UNVERIFIED, 0 GML, 0 matches |
| MITECO ERHIN network | 113 pértigas y 11 telenivómetros en Pirineos | Red pública identificada; descarga de geometrías/series pendiente |
| MITECO ASTER/VAFN | SWE/VAFN y caudales de fusión diarios modelados por celdas; informes semanales y cobertura/cota por teledetección | Referencia regional/modelada; no ground truth |
| Copernicus CLMS SWE | V1 5 km 2006–2024; V2 5 km 2024–presente con SWE y VAR | Producto identificado; ingesta ráster pendiente |
| Copernicus CLMS FSC/GFSC/WDS/SWS/SAR Wet Snow | FSC 20 m; otros productos 60 m según colección | Sentinel Hub/CDSE auth, collection IDs, QA y licencia por producto pendientes |
| Sentinel-2 L2A COG | Tres escenas reales de un tile, dos con nubosidad alta | PR #92 fusionada; pipeline de adquisición/lectura probado; licencia/metadata y validación pendientes |
| ECMWF IFS/AIFS/ENS | Tres ciclos distintos 14-12 18Z, 15-12 00Z y 06Z; 9 GRIB2 descargados | PR #93 fusionada; probe SUCCESS; habilidad local no evaluada, no activar como forecast operativo sin validación |
| CNIG MDT05 | DEM de terreno desnudo, elevación/pendiente/orientación | Derivados integrados; asociación a GIS oficial de pistas pendiente |
| Aramón | Estados open/closed individuales; espesor agregado por sector | Fuente oficial identificada; historial/automatización y términos por auditar; no es espesor por pista |

## Contratos de datos
- Cada registro conserva source_id, product_id, observation_time, ingestion_time, units, CRS, QC, uncertainty, license, checksum y support geometry.
- No convertir ausencia/NaN en cero.
- No convertir FSC/NDSI/SCL/SAR en espesor/SWE.
- No usar ASTER/VAFN o CLMS SWE como ground truth independiente si el propio modelo los asimila o comparte inputs.
- No extrapolar estaciones puntuales a pistas completas.
- No usar estados open/closed como proxy físico de nieve.
- No activar ingesta comercial sin licencias, estabilidad, auth, cuota y términos verificados.

## Próximos conectores
- Issue #98: CLMS SWE/FSC/snow-state.
- Issue #99: ERHIN/MITECO/ASTER y dataset de campo.
- Issue #100: estados históricos de pistas Aramón.
- Issue #110: series SAIH N003/N004.