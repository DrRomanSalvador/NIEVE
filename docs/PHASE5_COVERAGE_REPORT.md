# Fase 5 — informe de cobertura y estado de integración

**Corte de verificación:** 2026-12-13 UTC.  
**CI de descubrimiento:** workflow `phase5-public-data-discovery`, run #14, SHA `7c82a266f304c80e3f4f40c64e69dc1d2208dfc1`.  
**Punto de referencia:** 42.77 N, -0.36 W.  
**Regla de estado:** todos los datasets permanecen `NO_INTEGRADA`. La respuesta de un catálogo o una URL HTTP 200 no demuestra descarga de datos, CRS, resolución efectiva ni cobertura de píxeles.

| Entrada | Estado | Evidencia actual | Fecha / resolución | Incertidumbre y limitación |
|---|---|---|---|---|
| OSM piste:type=downhill | NO_INTEGRADA | Overpass ejecutado en CI; 0 geometrías válidas devueltas por la consulta de descubrimiento de 15 km. No se guarda GeoJSON candidato. | Consulta 2026-12-13; vector, escala/precisión no determinada. | El radio no es límite oficial de la estación. No se ha podido validar geometría, CRS reproyectado, cobertura real ni deduplicación sobre datos descargados. |
| GPX/GeoJSON oficiales de estación | AUSENTE | No recibidos en el repositorio ni en Library. | Sin fecha; resolución/precisión desconocidas. | Requiere entrega y metadatos de levantamiento de la estación. |
| IGN/CNIG MDT02 / MDT05 / PNOA-LiDAR | NO_INTEGRADA | Páginas PNOA-LiDAR y Centro de Descargas respondieron HTTP 200 en CI. No se descargó ninguna tesela. | MDT02: malla 2 m; MDT05: 5 m; cobertura MDT02 por completar. | No hay hoja, CRS/datum vertical ni incertidumbre de tesela local inspeccionados. Los productos MDS no deben confundirse con MDT. Fuente: https://pnoa.ign.es/pnoa-lidar/productos-a-descarga |
| Copernicus DEM GLO-30 | NO_INTEGRADA | Ficha oficial respondió HTTP 200; la consulta STAC CDSE no encontró colección COP-DEM en la página inicial/directa inspeccionada. No se descargó raster. | GLO-30: 30 m nominal; DSM. | La ficha oficial informa exactitud vertical absoluta <4 m (90% error lineal), pero no es una incertidumbre medida para esta tesela. DSM incluye vegetación/edificios y no equivale a MDT. Fuente: https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM |
| Sentinel-1 GRD | NO_INTEGRADA | Endpoint de colección CDSE HTTP 200; consulta STAC devolvió 100 registros (límite de consulta), todos con bbox que contiene el punto. Ejemplo más reciente: 2026-12-10T17:54:57Z. | Resolución efectiva depende de modo/producto; no se inspeccionó raster. | No se descargaron assets ni se verificaron CRS, calibración radiométrica, terrain correction, máscara de nieve húmeda o incertidumbre. |
| Sentinel-2 L2A | NO_INTEGRADA | Endpoint de colección CDSE HTTP 200; consulta STAC devolvió 100 registros (límite de consulta), todos con bbox que contiene el punto. Ejemplo más reciente: 2026-12-13T11:03:59Z; cloud_cover de metadatos 26.33%. | Bandas Sentinel-2 tienen resolución nominal de 10/20/60 m; no se verificó raster/tesela. | Cloud cover es metadato de escena, no máscara local de nubes. No se descargaron assets ni se derivó fracción de nieve. |
| Copernicus HR-S&I | NO_INTEGRADA | No apareció colección relacionada con nieve en el listado CDSE inspeccionado. URL CLMS devolvió 503 en CI tras reintentos; la documentación oficial está publicada. | FSC: 20 m; SAR Wet Snow y Wet/Dry Snow: 60 m. | CLMS indica que Wet/Dry Snow tiene estado de validación “Not yet validated”. Ningún producto fue descargado ni procesado. No aporta espesor ni SWE. Fuentes: https://land.copernicus.eu/en/faq/products y https://land.copernicus.eu/en/products/snow/high-resolution-wet-dry-snow |
| ERA5-Land | NO_INTEGRADA | Página del dataset HTTP 200. Script de descarga se ejecutó y devolvió `NOT_CONFIGURED`: faltan `CDSAPI_URL`, `CDSAPI_KEY` y `ERA5_DATE`. | Horario; 0.1° x 0.1°, resolución nativa aproximada 9 km. | Reanálisis/modelo, no medición local. No hay serie descargada ni backtest. Fuente: https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land |
| AEMET OpenData | NO_INTEGRADA | Página oficial HTTP 200; no se consultó catálogo de estaciones ni se descargaron series. | Estación/frecuencia por determinar. | Sin API key, metadatos de estación, distancia o desnivel calculados. |
| SAIH Ebro / CHE | NO_INTEGRADA | Página institucional HTTP 200; sin catálogo ni series descargadas. | Por determinar. | No se conoce cobertura efectiva, frecuencia, datum altimétrico ni licencia de la serie concreta. |
| Météo-France / SAFRAN-S2M | NO_INTEGRADA | Portal de datos abiertos HTTP 200; sin producto ni serie descargada. | Por determinar. | Resolución, acceso y licencia deben verificarse para el producto concreto. |
| Medidas de nieve de la estación | AUSENTE | No hay ficheros de espesor, densidad, agua líquida o porosidad calibrada. | Sin fecha, frecuencia o resolución espacial. | No existe base para calibración o validación pista a pista. |
| Snapshot meteorológico original de 336 filas | AUSENTE | La búsqueda de Library encuentra el resumen de 336 h en `alerts.json` y `for-001.json`, no el payload original completo de 336 filas. | Snapshot ID `cb4b56b69392e3e31931438d`; referencia 2026-12-13 a 2026-12-26. | Los resúmenes no permiten reconstruir fielmente las 336 filas ni revalidar el SHA canónico del payload original. |

## Resultado técnico de Fase 5

- Se añadieron `data/MANIFEST.yaml`, descarga exploratoria OSM, descubrimiento STAC CDSE, verificación HTTP de fuentes candidatas y descarga opcional ERA5-Land condicionada a secretos.
- Se añadió un contrato Pydantic para observaciones de estación: timestamp con zona horaria, coordenadas dentro de rango, valores finitos, variable medida obligatoria, agua líquida en fracción volumétrica `m3/m3`; los campos vacíos permanecen ausentes.
- El visor clasifica las capas como `MODELADO`, `SATELITE`, `MEDIDA_ESTACION_PUBLICA` y `MEDIDA_ESTACION_CLIENTE`, mostrando las tres últimas como no integradas/no recibidas.
- No se derivaron pendiente, orientación o altitud por pista; no se procesaron máscaras de nieve o nieve húmeda; no se calcularon distancias/desniveles a estaciones; no se hizo backtest contra ERA5-Land ni observaciones de estación.
- No se interpoló ni rellenó ninguna serie por pista.

**Conclusión:** el catálogo Sentinel confirma candidatos de adquisición con cobertura de bounding box sobre el punto, pero no existe aún una capa satelital verificada. Todos los datasets de Fase 5 permanecen `NO_INTEGRADA` o `AUSENTE`.
