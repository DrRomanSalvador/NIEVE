# Fuentes, derechos y activación

Este documento separa descubrimiento técnico, acceso, licencia, ingesta y redistribución. No se infiere autorización comercial de que una URL sea pública.

| Fuente | Uso previsto | Estado evidenciado en la rama | Condición de activación |
|---|---|---|---|
| AEMET 9445L / 9451F | Observación meteorológica local y productos de montaña | Adaptadores presentes; API key del titular requerida; el README indica feed no configurado | Clave por secreto, esquema oficial, station ID, timestamp/QC, términos y captura real |
| AEMET predicción municipal / BPA | Contraste 48 h y boletín de aludes | Ruta/adaptador identificados; disponibilidad y persistencia actuales no acreditadas aquí | Captura oficial, emisión/vigencia, atribución, ámbito y parser probado |
| SAIH Ebro N014 | Espesor/SWE observado | Acceso y términos de reutilización no verificados | Confirmación CHE/SAIH del feed, términos, unidades, QC y estación N014 |
| ECMWF AIFS | Forecast | Adaptador GRIB presente y probes documentados; módulo declara que no alimenta el motor | Ingesta/persistencia real, ciclos nuevos, cobertura de 15 días/6 h, checksum y consumo del WeatherProvider |
| ECMWF ENS | Incertidumbre | Descargas de miembros documentadas en probes; no equivale a ensemble operativo del motor | Persistir miembros/lead/variables y verificar percentiles, missingness y consistencia |
| NOAA GFS 0.25° | Segunda opinión | No acreditado como flujo integrado en este chequeo | Implementar y probar descarga, unidades, ciclos, licencia y comparación |
| CLMS SCE 500 m | Cobertura nival diaria | Catálogo/configuración identificados; raster no acreditado en el checkpoint | COG real, fecha, escala/offset, flags, nodata, CRS, QA y atribución |
| CLMS GFSC 20/60 m | Fracción de nieve y estado superficial | Producto identificado; ingesta efectiva no acreditada | STAC/COG, sensor, resolución, timestamp, QA y términos del producto |
| Sentinel-1 SAR | Nieve húmeda bajo condiciones documentadas | No acreditado como pipeline operativo | Escena real, polarización, algoritmo validado, máscara y QA |
| Sentinel-2 MSI | Cobertura visible | Tres escenas procesadas en un tile según README; nubosidad alta en dos; licencia/metadata por resolver | Licencia/metadata, escenas diversas, QA y evaluación espacial |
| Sentinel-3 SLSTR / Landsat | Contraste satelital | No acreditado como ingesta operativa | Producto concreto, resolución, fechas, QA y términos |
| NSIDC AMSR2 SWE | SWE regional independiente de otros modelos | No acreditado como serie local ingerida | Producto/version, escala espacial, licencia, QA y límites de resolución |
| ERA5-Land | Reanálisis histórico | Fuente identificada; serie local no descargada en el checkpoint | CDS credentials, descarga, metadatos, licencia y etiqueta REANALYSIS |
| CERRA-Land | Reanálisis regional | Fuente identificada; no operativo acreditado | Dataset/producto concreto, fechas, descarga, licencia y etiqueta REANALYSIS |
| Copernicus DEM | Contexto topográfico | Identificado; cobertura/QA por producto a cerrar | DEM con hash, CRS/datum, resolución y NoData |
| OpenStreetMap | Cartografía de visualización | Uso sujeto a ODbL y atribución | Mantener atribución, compartir derivados según ODbL; no tratar como geometría oficial del operador |
| ERHIN | Contexto histórico/inventario | Documentos adquiridos; series y GIS con bloqueos explícitos | No ingerir campo ni redistribuir sin autorización/licencia específica |

## Reglas

1. Cada observación/forecast/satélite/reanálisis/contexto se almacena en clases distintas.
2. Mantener payload raw, checksum, fecha de descarga y tiempo válido.
3. No interpolar ni rellenar faltantes con cero.
4. No mezclar observaciones y forecasts en una misma serie sin tipo explícito.
5. No etiquetar reanálisis como observación actual.
6. No derivar espesor de nieve de FSC/NDSI/SAR.
7. No activar fuentes con términos de reutilización no verificados.
8. No utilizar datos privados del operador sin autorización escrita.

## Disponibilidad

Las fuentes públicas no garantizan disponibilidad continua ni latencia fija. Un proceso de refresco periódico solo puede ser best-effort; el dashboard debe publicar `last_success_at`, `valid_time`, `stale_after`, `status` y `failure_reason`.
