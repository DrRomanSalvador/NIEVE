# P1 — arquitectura predictiva de cinco capas y contrato de validación

**Estado inicial:** [VERIFICADO] Los adaptadores de fuentes públicas y catálogos P1 están integrados en main. [AUSENTE / NO VERIFICADO] No existe evidencia de un modelo multimodelo de previsión calibrado, un balance de manto validado ni un backtest temporal y espacial independiente que permita publicar métricas de precisión.

## 1. Arquitectura obligatoria

Las capas son independientes, versionadas y enlazadas mediante identificadores de procedencia. Una capa posterior no puede reinterpretar el tipo de evidencia de una anterior.

| Capa | Contenido | Contrato de salida | Prohibición |
|---|---|---|---|
| L1 Observaciones meteorológicas y nivológicas | AEMET, SAIH, ERHIN y medidas de campo autorizadas | Valor, unidad, estación/punto, elevación, hora válida, hora de captura, método, calidad, licencia y soporte espacial/temporal | No convertir una estación o campaña en observación por pista |
| L2 Previsión meteorológica multimodelo y ensembles | Modelos NWP, pasadas, miembros, ciclos y reanálisis diferenciados | Modelo/familia, ciclo, miembro, variable, unidad, lead time, grid/cota, emisión, validez, dispersión y frescura | No contar modelos correlacionados como evidencia independiente; no presentar P10/P50/P90 sin miembros y evaluación |
| L3 Observación satelital de cobertura y estado | CLMS HR-WSI, Sentinel-1/2 y productos autorizados | Producto/versión, sensor, tile/píxel, resolución, máscara de nube/sombra/calidad, adquisición y publicación | Cobertura/estado no equivale a espesor, densidad o SWE |
| L4 Topografía oficial y variables derivadas | CNIG/IGN e IGEAR MDT/LiDAR con metadatos completos | CRS, datum vertical, época, resolución efectiva, NoData, checksum; elevación, pendiente, orientación y exposición derivadas con versión del algoritmo | DEM describe terreno, no superficie de nieve; GIS público no es trazado certificado de Aramón |
| L5 Modelo físico-estadístico de evolución del manto | Balance de masa/energía, asimilación, parametrización por cota/orientación/pendiente y calibración | Estado de manto separado de mediciones, parámetros/versiones, incertidumbre, inputs exactos y huella reproducible | No publicar salida como medida; no calibrar con el mismo conjunto usado para evaluar |

Cada registro conserva source_id, source_owner, source_url, retrieved_at_utc, valid_time_utc, issued_at_utc cuando aplique, spatial_support, temporal_support, measurement_or_model, units, quality_flag, license_status, parser_version, raw_sha256 y dataset_version. Los valores ausentes permanecen nulos; cero solo es cero cuando la fuente lo informa.

## 2. Contrato de evaluación mínimo

La evaluación se ejecuta sobre pares pronóstico–observación independiente con soporte espacial, variable, unidad, ventana de acumulación y tiempo válidos equivalentes. Las métricas se estratifican por banda de elevación, horizonte, estación/área y temporada cuando el tamaño muestral lo permita.

| Objetivo | Métricas mínimas | Condición de emparejamiento |
|---|---|---|
| Temperatura por cota | N, sesgo, MAE, RMSE | Misma estación/área, cota y hora válida; registrar error de representatividad |
| Precipitación por cota | N, sesgo, MAE, RMSE; ocurrencia si se predefine | Misma ventana de acumulación y fase/unidad |
| Cobertura nival | Sesgo, MAE, RMSE de fracción 0–1 y clasificación si se predefine | Misma huella/soporte, fecha, máscara de calidad y definición |
| Acumulación | Sesgo y MAE de incremento SWE/masa sobre ventana idéntica | Observación de campo/SWE independiente; snowfall AEMET 24 h no es profundidad total |
| Fusión | Sesgo y MAE de pérdida SWE/masa sobre ventana idéntica | Medida independiente de cambio SWE o equivalente validado; no inferir fusión desde simple cambio de cobertura |
| Pérdida de nieve | Brier, POD, FAR, CSI, calibración probabilística y lead time | Evento y umbral definidos antes del test a partir de observación independiente |

La biblioteca backend/app/model_validation.py implementa un evaluador puro de métricas y particiones: sesgo/MAE/RMSE, estratificación por bandas de cota, fracción de cobertura, sesgo de acumulación/fusión, métricas de evento de pérdida de nieve, cobertura empírica P10–P90, comparación pareada contra referencia y particiones temporales/espaciales. No entrena ni calibra el modelo, no ingiere fuentes y no emite precisión si no hay pares válidos.

## 3. Backtesting y prevención de fuga de información

1. Temporal: forward chaining por forecast_issued_at_utc; entrenamiento/calibración preceden al periodo test. Las pasadas de una misma inicialización no pueden quedar repartidas entre train y test.
2. Espacial: holdout de estaciones, subcuencas o unidades de terreno completas; no repartir muestras de un emplazamiento entre train y test.
3. Doble holdout: publicar evaluación temporal y espacial independientes. Añadir evaluación por temporada y banda de elevación cuando existan datos suficientes.
4. Referencias: comparar en los mismos case_id contra persistencia, climatología estacional y modelo operativo de referencia disponible.
5. Calibración: ajustar parámetros y probabilidades únicamente en train/validation. Congelar parámetros antes de abrir el test.
6. Ensembles: conservar miembros y familias. Informar número de familias independientes; no aumentar pesos por simple número de proveedores.
7. Incertidumbre: cobertura P10–P90, anchura media y sesgo P50. La cobertura empírica se informa; no se presupone que los cuantiles estén calibrados.
8. Muestras: publicar N, ausencias, cobertura espacial, periodo y reglas de exclusión. Sin muestra suficiente, estado INSUFFICIENT_PAIRED_DATA, no cero error.

## 4. Puertas de activación de la previsión

- L1: licencia y acceso revisados; estación identificada; esquema, unidades, huso y calidad validados; serie descargada con hash.
- L2: al menos dos familias de modelos solo si ciclos, rejillas, unidades, miembros y licencias son comprobables; medir disponibilidad, latencia y frescura por ciclo.
- L3: producto y versión identificados; raster real descargado; CRS, resolución, nodata, máscaras y QA procesados. Catálogo STAC/OData sin raster no supera esta puerta.
- L4: DEM real descargado; CRS/datum vertical/época/resolución/NoData/checksum comprobados; derivadas reproducibles. GetCapabilities no supera esta puerta.
- L5: balance físico con conservación de masa/energía y pruebas unitarias; calibración separada; backtest OOS temporal y espacial; comparación con referencias; resultados auditables.

Cada fuente pasa por licencias, pruebas técnicas y evidencia de valor antes de ACTIVE. El estado de una fuente no implica que el modelo que la consume esté validado.

## 5. Estado de evidencia

- [VERIFICADO] P1 incorpora adaptadores y consultas de fuentes públicas AEMET, Aramón histórico, SAIH, CHE/MITECO ERHIN, Copernicus CLMS, ICEARAGON/IGEAR y CNIG/IGN.
- [VERIFICADO] Se preservan límites de soporte: observación puntual, campaña, parte sectorial, producto modelado de cuenca, clasificación satelital y topografía.
- [AUSENTE / NO VERIFICADO] Descarga/validación de todos los rásteres CLMS y DEM por cada zona de interés; algunas rutas requieren credenciales.
- [VERIFICADO] Existe un adaptador L2 aislado para ECMWF IFS control, AIFS Single y ensemble IFS de 50 miembros, con descarga GRIB2, ciclo común obligatorio, extracción al nodo de rejilla más cercano, checksum y persistencia append-only separada. El flag ECMWF_OPEN_DATA_ENABLED permanece false por defecto.
- [AUSENTE / NO VERIFICADO] Tres descargas completas reales en tres ciclos distintos. El workflow de PR comprueba un bundle completo; el workflow programado `ecmwf-open-data-probe.yml` archiva una comprobación completa por ciclo para acreditar estabilidad sin contar reintentos del mismo ciclo. La fuente permanece DISCOVERED y no se activa comercialmente todavía.
- [AUSENTE / NO VERIFICADO] Dataset independiente suficiente para calibrar y validar por cota y área.
- [AUSENTE / NO VERIFICADO] Backtest OOS con métricas de temperatura, precipitación, cobertura, acumulación, fusión y pérdida de nieve.
- [MODELADO] El motor actual sigue siendo un modelo experimental de cribado, no un predictor nivológico calibrado.

## 6. Criterio de aceptación P1 predictivo

P1 predictivo solo podrá marcarse PASS cuando las cinco capas tengan contratos y procedencia implementados; los datos reales superen puertas de licencia y calidad; existan observaciones independientes emparejables; el backtest temporal y espacial esté congelado antes de evaluar; los modelos de referencia se comparen en idénticos casos; las métricas se publiquen por cota/horizonte con N y ausencias; y la habilidad mejore frente a referencias sin degradar estratos relevantes. La integración de conectores por sí sola no satisface este criterio.
