# P1 — Arquitectura predictiva de cinco capas

**Issue:** [#78](https://github.com/DrRomanSalvador/NIEVE/issues/78)  
**Base de diseño:** `main` en `3d8a7a3dbb78a1eda6acbb921edfdca81275aee3`  
**Estado:** contrato arquitectónico; no acredita implementación ni validación.

## 1. Objetivo

Construir un sistema multimodelo de evolución del manto nival por cota y unidad espacial, con fuentes oficiales/públicas, procedencia verificable, detección de obsolescencia y evaluación predictiva independiente. El número de conectores no es una métrica de éxito. La métrica de éxito es la mejora reproducible frente a referencias, fuera de muestra.

## 2. Arquitectura lógica

```text
L1 Observaciones meteorológicas y nivológicas ─┐
L2 Previsiones multimodelo + ensembles ─────────┤
L3 Satélite: cobertura y estado de nieve ───────┼─> contrato temporal/espacial común
L4 Topografía oficial + derivados ─────────────┘          |
                                                          v
                                            L5 Modelo físico-estadístico
                                                          |
                                     calibración / backtest / incertidumbre
                                                          |
                                      API, métricas y visualización shadow
```

Las capas 1–4 son entradas con semántica distinta. L5 consume únicamente entradas tipadas, con unidades y soporte espacio-temporal explícitos. Una clasificación satelital no se transforma en una observación de espesor. Un forecast no se convierte en observación. Un DEM describe terreno, no superficie de nieve.

### L1. Observaciones meteorológicas y nivológicas

Admitir estaciones, transectos, sondeos, campañas y sensores solo con metadatos de emplazamiento y método. Campos mínimos: variable, valor, unidad SI, station_id, lat/lon, elevación y datum, observed_at, received_at, instrumento, método, calibración, QC flags, incertidumbre, fuente, licencia, soporte espacial y checksum del original.

Separar observaciones meteorológicas de mediciones del manto (espesor, SWE, densidad, temperatura del manto, humedad líquida, dureza y estratigrafía). Conservar valores corregidos y originales sin sobrescribirlos. Una estación representa su emplazamiento; no se asigna a una pista sin un método validado.

### L2. Previsiones multimodelo y ensembles

Clave de identidad: proveedor + modelo + ciclo/init_time + lead_time + miembro + variable + nivel/cota + geometría/grid + versión del producto. Conservar cada ciclo; no concatenar horas de pasadas diferentes para aparentar continuidad. Normalizar UTC y SI sin borrar unidades originales. Guardar resolución horizontal/vertical, método de interpolación, hora de descarga y latencia.

Un ensemble requiere miembros identificables y distribución explícita. Los modelos deterministas no se convierten en miembros sintéticos. Los modelos derivados del mismo sistema o condiciones iniciales correlacionadas se agrupan para evitar doble recuento. P10/P50/P90 solo se publican si el conjunto de miembros y la metodología están definidos y evaluados.

### L3. Observación satelital de cobertura y estado

Separar catálogo, metadatos y producto ráster procesado. Registrar sensor, plataforma, órbita/pasada, acquisition_time, publication_time, pixel size, CRS, bandas, producto/colección/versión, QA, máscara de nubes, sombra y relieve, algoritmo, checksum y licencia.

FSC/NDSI/SCL/SAR wet-snow son fracción de cobertura o clasificación del estado según producto. No son espesor, densidad, SWE ni continuidad transitable. La resolución de píxel y la mezcla de píxeles deben limitar cualquier agregación a pista. Sin referencia independiente, el producto se presenta como observación satelital clasificada, no como verdad de campo.

### L4. Topografía oficial y variables derivadas

Priorizar IGEAR/CNIG/IGN y productos oficiales con términos por dataset verificados. Conservar titular, identificador de producto, fecha/época de adquisición, resolución, CRS horizontal, datum vertical, unidades, NoData, precisión declarada, licencia y checksum.

Derivar elevación, pendiente, orientación, curvatura y exposición mediante algoritmos versionados y parámetros reproducibles. Conservar raster fuente y resolución nativa; no generar precisión aparente por remuestreo. Vincular a pistas solo cuando exista geometría con procedencia y licencia compatibles. OSM es cartografía comunitaria, nunca GIS oficial del operador.

### L5. Modelo físico-estadístico de evolución del manto

Separar: forzantes meteorológicos; estado del manto; parámetros; condiciones de contorno; observaciones asimiladas; salidas; incertidumbre. Formular explícitamente balance de masa/energía y procesos incluidos/excluidos: acumulación, fase de precipitación, fusión, radiación, lluvia sobre nieve, infiltración/percolación, compactación, sublimación y transporte eólico cuando haya datos y formulación justificables.

Cada ejecución debe ser reproducible por model_version, parameter_set, input_snapshot_ids, forcing_model/cycle, spatial_unit, elevation_band, initialization_time y code_sha. No introducir parámetros calibrados usando el periodo reservado para test. La asimilación de medidas debe mantener trazabilidad y no convertir una estimación en observación.

Si faltan medidas independientes, el resultado se etiqueta [MODELADO] o [ESCENARIO] y se abstiene de cuantificar espesor/SWE cuando no haya soporte suficiente.

## 3. Contrato común de procedencia y calidad

Cada registro o producto debe conservar, como mínimo:

- `record_id`, `layer`, `source_id`, `provider`, `product_id`, `product_version`.
- `observed_at`, `valid_time`, `issue_time`, `retrieved_at`, `received_at`, `age_seconds`, `latency_seconds`.
- `geometry` o `spatial_unit_id`, `spatial_support`, `elevation_m`, `elevation_band`, `crs`, `grid_resolution_m`.
- `variable`, `value`, `unit`, `qc_status`, `qc_flags`, `uncertainty`, `missing_reason`.
- `licence_id`, `commercial_use_status`, `attribution`, `terms_snapshot_hash`.
- `raw_checksum`, `transform_id`, `transform_version`, `schema_version`.

Estados de fuente/producto: `DISCOVERED`, `TERMS_REVIEW`, `LICENSE_OK`, `TECHNICAL_PROBE`, `SCHEMA_VALIDATED`, `VALUE_REVIEW`, `ACTIVE`, `DEGRADED`, `STALE`, `DISABLED`, `REJECTED`.

Reglas:
1. Acceso público no implica derecho de reutilización comercial; licencia de datos, términos de API y redistribución se evalúan por separado.
2. Una fuente no se activa hasta verificar términos concretos, atribución, límites, endpoint y tres sondeos estables con esquema válido.
3. Ingesta idempotente, UTC/SI, checksum, límites de tasa, backoff, circuit breaker y caché del último dato válido.
4. Si se sirve last-good, mostrar su timestamp y edad; nunca presentarlo como actualización nueva.
5. Ausente, nulo, NaN, dato inválido y cero físico son estados distintos. Nunca imputar ausencia a cero.
6. No mezclar soporte de estación, píxel, cuenca, grid y pista.
7. No almacenar credenciales en el repositorio ni aceptar términos/cuentas en nombre del propietario.

## 4. Protocolo de validación predictiva

### Métricas mínimas

| Dominio | Métricas mínimas | Estratificación |
|---|---|---|
| Temperatura | bias, MAE, RMSE | cota, estación, modelo, horizonte y estación del año |
| Precipitación | bias, MAE, RMSE; ocurrencia/intensidad con métricas apropiadas | cota, estación, horizonte, fase cuando haya referencia |
| Cobertura nival | MAE de FSC y/o IoU/F1 con máscara de calidad | elevación, orientación, cobertura de nubes, producto |
| Acumulación | bias, MAE, RMSE de ΔSWE o Δespesor solo con referencia comparable | cota, orientación, intervalo temporal |
| Fusión/pérdida | bias/MAE/RMSE de ΔSWE/Δespesor y detección de episodios | cota, orientación, episodio y lead time |

Para anticipar episodios de pérdida de nieve: definir el evento y umbral antes de evaluar; medir POD/recall, FAR, precision, CSI, falsas alarmas y lead time. No definir el umbral después de ver el test.

### Diseño experimental

- Backtest temporal bloqueado por temporadas completas; no mezclar aleatoriamente filas horarias entre train/test.
- Validación espacial por estación, banda altitudinal o sector retenido; evitar que medidas del mismo episodio/sensor aparezcan en train y test.
- Comparadores mínimos: persistencia y climatología apropiada; añadir baseline meteorológico/degree-day simple cuando sea pertinente y reproducible.
- Comparación por modelo, ensemble, fuente y ablación de cada capa.
- Congelar protocolo, umbrales, particiones y métricas antes de abrir el test final.
- Informar N, cobertura temporal/espacial, faltantes, QC, incertidumbre y limitaciones junto a cada métrica.
- Reportar intervalos de incertidumbre de métricas cuando el tamaño muestral lo permita.
- Evaluar calibración probabilística (p. ej. Brier/reliability) solo cuando se produzcan probabilidades bien definidas.
- No declarar validación independiente sin referencia externa no utilizada en calibración, protocolo reproducible y resultados auditables.

## 5. Estado de partida del repositorio

[AUSENTE / NO VERIFICADO] La existencia de registros documentales para AEMET, ERHIN/CHE, CLMS/Copernicus, IGEAR, SAIH Ebro, archivo público de partes Aramón y otros proveedores no acredita que estén conectados, descargando, licenciados para uso comercial o validados.

[VERIFICADO en código/documentación de main 3d8a7a3] Existe un pipeline geoespacial para tracks aportados, DEM en memoria y análisis Sentinel; sus propios contratos exigen metadatos y no autentican por sí mismos al proveedor. P0 mantiene desactivado por defecto el router geoespacial y el scheduler de ingesta.

[VERIFICADO en registro] AEMET, ERHIN, CLMS, IGEAR y SAIH figuran como fuentes descubiertas o pendientes de términos/pruebas. El archivo público de partes Aramón tiene derechos comerciales no establecidos. No se debe cambiar esos estados por el mero hecho de documentarlos.

[AUSENTE / NO VERIFICADO] No hay en el estado P0 evidencia de una colección de observaciones nivológicas independientes, DEM oficial descargado y validado, productos satelitales procesados para Formigal, ensemble multimodelo integrado, ni backtest independiente del modelo del manto.

## 6. Secuencia de implementación P1

- **P1-A — Auditoría de datos:** inventario de productos reales, cobertura, variables, cadencia, licencias y términos; tres probes por endpoint cuando proceda.
- **P1-B — Contratos:** schemas tipados por capa, provenance ledger, freshness monitor, validación de unidades/CRS/datum y tests de idempotencia.
- **P1-C — Adaptadores:** activar en staging solo productos con licencia y estabilidad aprobadas; fixtures claramente segregados.
- **P1-D — Topografía:** ingestión de DEM/LiDAR oficial y derivados por cota/orientación/pendiente con versionado y QA.
- **P1-E — Satélite y observaciones:** catálogo y descarga controlada; productos de cobertura/estado y observaciones nivológicas independientes con QC.
- **P1-F — Modelo y evaluación:** baseline reproducible, backtest temporal/espacial, comparadores, métricas desglosadas y ablación.
- **P1-G — Presentación:** API y panel con fuente, edad, resolución, incertidumbre, QC, estado de validación y abstención.

## 7. Puertas de aceptación

P1 no se declara completado hasta:
1. Cinco capas separadas en código, esquema y API/UI.
2. Al menos un producto por capa realmente ingerido y verificado en staging; si un producto requiere permiso/clave, queda explícitamente no activo y se documenta el bloqueo.
3. Detección stale/degraded y last-good con edad visible, probada con fixtures.
4. Licencia comercial y atribución revisadas por producto activado.
5. Features topográficas verificadas contra producto fuente y metadatos.
6. Backtest temporal y espacial ejecutable desde clon limpio con benchmarks.
7. Métricas requeridas publicadas con N y cobertura, o marcadas AUSENTE si faltan referencias independientes.
8. Sin regresiones en hash canónico de snapshots, umbrales científicos existentes, persistencia ni contratos P0.
9. Producción en shadow mode; ninguna salida controla operaciones ni se presenta como validación científica.

**La ausencia de datos de referencia no bloquea construir el pipeline, el baseline o el protocolo; sí bloquea afirmar que el modelo está calibrado o validado.**
