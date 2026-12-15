# Estado de evidencia científica y gates — 15-12-2026

## Dictamen

**Clasificación: PREDICTIVE_MVP_NOT_VALIDATED.** La release desplegada incluye capacidades operativas NieveOps, pero no acredita un predictor de evolución del manto validado para Formigal ni Panticosa. Este documento es un control de claims y una fotografía de evidencia; no convierte fuentes identificadas en datos ingeridos.

## Identidad de release observada

- Repositorio: `DrRomanSalvador/NIEVE`.
- `main` observado: `aea74a44f9477cecf1332110381b774ca6f44d93`.
- PR #114: fusionada; CI de su head run `49598899797` completó los siete trabajos obligatorios; ECMWF live probe skipped. Main-push CI run `49600895787`: siete jobs SUCCESS y ECMWF live probe SKIPPED.
- Railway: deployment `e5b27b73-9f66-4981-80d7-57e300b521f6`, asociado al SHA anterior, estado `SUCCESS`; estado de entorno consultado: servicio NIEVE `online`, 1/1 réplicas.
- [VERIFICADO] CI main-push run `49600895787`, job `w42-audit` SUCCESS, ejecutó GET de `/api/health`, `/ready` y `/api/metadata`; confirmó `build_sha=aea74a44f9477cecf1332110381b774ca6f44d93`, `ready.status=ready`, `persistence.auto_init=false`, `forecast_mode=demo`, `ingestion_scheduler_enabled=false`, `geoprocessing_api_enabled=false` y `commercial_forecast_configured=false`. Logs del job `152743591545`.

## Matriz de gates científicos

| Gate | Estado | Evidencia disponible | Condición para avanzar |
|---|---|---|---|
| DESIGN | PASS — alcance definido | Issue #115 y contrato P1 | Mantener alcance por variable/soporte |
| IMPLEMENTED | PARTIAL | Adaptadores, probes, catálogo, calibradores con fixtures; baseline experimental una capa | Completar adquisición/engine sin atribuir capacidad a fixtures |
| ECMWF adicionales | NOT MET | 3 ciclos descargados: 14-12 18Z, 15-12 00Z y 15-12 06Z; coinciden con ciclos ya registrados en PR #93 y no son dos ciclos adicionales | Obtener 2 inicializaciones realmente nuevas respecto del manifiesto histórico; GRIB metadata, checksum y cobertura de ambos resorts |
| L1 observaciones independientes | NOT READY | ERHIN 2013/14: 44 filas, 38 medidas, 6 UNREAD, 22 sitios y 2 fechas; SAIH N003/N004 tienen fichas/resúmenes agregados; probe histórico anónimo: 0 filas nuevas | Series/observaciones con timestamp, unidad, QC, instrumento, coordenadas, licencia y soporte compatibles |
| ERHIN GIS | NOT READY | MITECO publica inventarios GIS GML/SHP; el probe del repo terminó ROBOTS_UNVERIFIED, 0 GML y 0 matches | Descargar por canal oficial permitido, registrar bytes/SHA/CRS/licencia y ejecutar join exacto |
| CLMS | NOT READY | Productos FSC 20 m, SWE 5 km y snow-state 60 m identificados; raster ingestion no acreditada en este checkpoint | Payloads reales, QA, fechas, versión, CRS, resolución, nodata y licencia |
| Topografía / resort geometry | PARTIAL | CNIG MDT05 y derivaciones descritas; geometría oficial completa por pista no verificada | DEM con hash/CRS/datum/NoData y geometría oficial autorizada por resort |
| Dataset coincidente | NOT READY | No hay forecast emitido emparejado con observación posterior compatible y auditable | Manifiestos, UTC, unidades SI, CRS, QC, hashes y emparejamiento sin leakage |
| PRECALIBRATION_BACKTESTED | NOT MET | Baseline ERHIN anual publicado; no evalúa forecast ECMWF ni evolución de espesor/SWE | Misma muestra para persistencia, climatología, NWP crudo y baseline NIEVE; holdouts bloqueados |
| CALIBRATED | NOT MET | Calibradores estadísticos probados con fixtures; no ajuste empírico con datos independientes | Calibrar solo en train/validation después de DATA_READY y backtest pre-calibración |
| SEALED_OOS_EVALUATED | NOT MET | Sin test externo sellado | Evaluación temporal y espacial no consultada, con intervalos por bloques |
| Panticosa | NOT EVALUABLE | N004 Bachimaña y sensor AEMET PanticosaIa identificados; no hay serie independiente completa emparejada ni geometría oficial de pistas | Datos propios suficientes; no transferir Formigal ni sustituir por catálogo/OSM |
| VALIDATED_FOR_SCOPE | NOT MET | No se ha demostrado mejora fuera de muestra frente a referencias | Superar todos los gates anteriores y documentar alcance exacto validado |

## Lectura correcta de las fuentes oficiales

### MITECO / ERHIN

La página oficial publica inventarios cartográficos de pértigas y telenivómetros en formatos SHP y GML INSPIRE, escala 1:25.000, actualización indicada 02/03/2022, con reutilización libre y gratuita si se atribuye: «© Ministerio para la Transición Ecológica y el Reto Demográfico». El inventario ubica instrumentos; no contiene por sí mismo la serie histórica de mediciones. La existencia de los enlaces no prueba que el contenido se haya descargado o incorporado.

- Programa ERHIN: https://www.miteco.gob.es/es/cartografia-y-sig/ide/descargas/agua/programa-erhin.html
- Descripción del programa y campañas de campo, teledetección y modelos hidrológicos: https://www.miteco.gob.es/es/agua/temas/evaluacion-de-los-recursos-hidricos/erhin/info-programa-erhin.html
- Publicaciones e informes: https://www.miteco.gob.es/es/agua/publicaciones/erhin_publicaciones_documentacion.html

El catálogo de Datos Abiertos MITECO expone además dos fichas espaciales públicas:
- Pértigas ERHIN: dataset `8a82bf1c-238f-4184-b37c-955e68ecc23d`, identificador INSPIRE `ESMAGRAMADGAPHERHINPERTIGA0052`, CRS declarado EPSG:4258. La ficha enumera recursos WMS, ATOM XML, WMTS y descargas SHP/GML.
- Telenivómetros ERHIN: dataset `533e50fe-0a30-4aea-b31c-6f5ae36e0e40`, identificador INSPIRE `ESMAGRAMADGAPHERHINTELENIV0053`, CRS declarado EPSG:4258. La ficha describe la red de registro continuo integrada en sistemas SAIH y enumera recursos WMS, ATOM XML, WMTS y descargas SHP/GML.

El catálogo clasifica las fichas como públicas; la página cartográfica de MITECO declara la reutilización gratuita con atribución. Ninguna de esas fichas prueba que se haya descargado el fichero, que el WMS entregue una serie temporal ni que los datos de sensores sean accesibles sin autorización. Mantener el gate de ingesta cerrado hasta inspeccionar el recurso concreto, el payload y sus términos.

- https://catalogo.datosabiertos.miteco.gob.es/catalogo/dataset/8a82bf1c-238f-4184-b37c-955e68ecc23d
- https://catalogo.datosabiertos.miteco.gob.es/catalogo/dataset/533e50fe-0a30-4aea-b31c-6f5ae36e0e40

### AEMET

El Informe Anual 2024 indica instalación de sensores láser de espesor de nieve en Formigal-Sarrios y PanticosaIa, entre otras estaciones. Es evidencia de instrumentación instalada en 2024, no evidencia de que las series históricas estén abiertas, descargadas o validadas.

- Informe Anual 2024, apartado de observación: https://www.aemet.es/documentos/es/conocenos/a_que_nos_dedicamos/informes/AEMET-InformeAnual-2024.pdf

### ECMWF

Open Data mantiene un archivo rodante de los 12 ciclos más recientes (aproximadamente 2–3 días). Para hindcasts multitemporada se necesita un archivo histórico autorizado. No reconstruir forecasts históricos a partir de análisis o reanálisis.

- https://www.ecmwf.int/en/forecasts/datasets/open-data
- https://www.ecmwf.int/en/forecasts/access-forecasts/access-archive-datasets

### Copernicus CLMS

Mantener separadas las variables: FSC es fracción de cobertura; SWE es equivalente en agua; los productos de estado superficial describen wet/dry snow. No convertir una clase de cobertura o un píxel en espesor por pista.

- https://land.copernicus.eu/en/products/snow/fractional-snow-cover
- https://land.copernicus.eu/en/products/snow

## Reglas de aceptación y no-regresión

1. Toda cifra debe llevar periodo, variable/métrica, unidad, soporte espacial, N y fuente.
2. Observación, forecast, análisis/reanálisis, producto derivado y salida modelada son clases distintas.
3. No imputar faltantes como cero; no convertir FSC/NDSI/SAR en espesor o SWE.
4. No usar observaciones posteriores a t0 ni productos que asimilen la misma observación que se puntúa.
5. No calibrar ni seleccionar hiperparámetros sobre el holdout externo.
6. No mezclar Formigal y Panticosa en un único score que oculte cobertura desigual.
7. Si la verdad terreno Panticosa es insuficiente, declarar NOT EVALUABLE; no usar datos sintéticos.
8. No cambiar hash canónico, umbrales protegidos ni módulos protegidos como atajo de validación.
9. Cada gate PASS requiere artefacto reproducible, SHA, manifiesto/hash, logs y métricas calculadas sobre datos reales.

## Próxima secuencia técnica

1. Reconciliar el manifiesto ECMWF histórico y descargar dos ciclos realmente nuevos, con validación GRIB y cobertura espacial de ambos dominios.
2. Probar los enlaces oficiales MITECO solo mediante rutas permitidas por el proveedor; conservar el estado ROBOTS_UNVERIFIED si no se puede verificar la política.
3. Solicitar/obtener por canal oficial las series AEMET y SAIH con metadatos/QC; no inferir acceso a partir de la existencia del sensor.
4. Descargar y validar los productos CLMS seleccionados; registrar licencia y dependencia de productos gap-filled.
5. Construir dataset coincidente y protocolo de holdout antes de ejecutar comparativas.
6. Ejecutar backtest pre-calibración; solo si hay soporte suficiente, implementar/ajustar el modelo multicapa.
7. Sellar el test externo y evaluar Formigal y Panticosa separadamente.

## Separación comercial

- **NieveOps desplegado:** planificación semanal basada en histórico y escenarios, calidad de CSV/datos y backtest baseline; sin optimizador de turnos, forecast entrenado de afluencia ni optimizador de nieve producida.
- **Plataforma predictiva de nieve:** prototipo experimental; no forecast operativo activo ni predictor calibrado/validado.
- **Oferta admisible hoy:** implantación/evaluación por hitos con alcance, datos y criterios de aceptación explícitos. No venderlo como predictor terminado, validado o capaz de optimizar costes de Aramón.

Última revisión: 15-12-2026. Fuente de estado: main, PR #114, Railway environment status, issue #115, artefactos y logs CI documentados en el issue.
