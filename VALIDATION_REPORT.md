# Informe de validación NIEVE — estado inicial

**Fecha de corte:** 2026-12-19  
**Estado:** **BLOCKED — no existe validación de piloto sobre una temporada real del cliente.**

## Evidencia disponible en el repositorio
- El README de main indica que el motor físico-estadístico sigue siendo experimental/no calibrado para el ámbito local y que los gates DATA_READY, PRECALIBRATION_BACKTESTED, CALIBRATED, SEALED_OOS_EVALUATED y VALIDATED_FOR_SCOPE no están superados.
- Dataset ERHIN de campaña 2013/14: 44 registros, 22 sitios y 2 fechas; no constituye una serie temporal completa de una temporada por estación/pista.
- Los resúmenes históricos SAIH 2025–2026 son agregados diarios/mensuales/anuales; no equivalen a una serie bruta completa alineada con predicciones.
- El inventario incluye productos modelados/reanálisis y satelitales; no son ground truth de profundidad local.
- No se ha recibido un dataset histórico del operador ni etiquetas ROS operativas para este piloto.

## Métricas
| Métrica | Resultado |
|---|---|
| MAE profundidad (cm) | **N/D — sin conjunto de test elegible** |
| RMSE profundidad (cm) | **N/D — sin conjunto de test elegible** |
| ROS precision | **N/D — sin etiquetas de evento verificadas** |
| ROS recall | **N/D — sin etiquetas de evento verificadas** |
| ROS falsos positivos | **N/D — sin etiquetas de evento verificadas** |
| Baseline persistencia | No ejecutado sobre datos del cliente |
| Baseline climatología | No ejecutado sobre datos del cliente |
| Calibración probabilística | No demostrada |

No se sustituyen métricas ausentes por cero ni se calculan métricas con datos sintéticos. No se afirma que el modelo supere un baseline.

## Protocolo requerido
1. Congelar variable objetivo, unidad, soporte espacial, horizonte, reglas QC y exclusiones.
2. Separar entrenamiento y evaluación mediante validación temporal forward-chaining; mantener una temporada o bloque final sellado.
3. Comparar modelo, persistencia y climatología sobre exactamente los mismos timestamps/casos.
4. Reportar N, cobertura, missingness, bias, MAE, RMSE y skill; por estrato solo cuando N sea suficiente.
5. Para ROS, definir evento y ventana antes del análisis; reportar matriz de confusión, precision, recall, tasa de falsos positivos y prevalencia.
6. Si se publican probabilidades, comprobar fiabilidad y calibración con datos independientes; de lo contrario etiquetarlas como no calibradas.

## Limitaciones
No predice apertura oficial de pistas, seguridad de personas, avalanchas ni condiciones locales no observadas. No mide directamente el espesor de cada pista a partir de reanálisis o píxeles satelitales. Un dato ausente significa desconocido, no ausencia de nieve.

**Conclusión:** no hay resultados cuantitativos válidos para sustentar una afirmación de skill o una validación comercial. La actividad posible es un piloto de adquisición y validación condicionado a datos reales del cliente.

## Auditoría ampliada de fuentes públicas — 19-12-2026

Se ha añadido `docs/agent/PUBLIC_DATA_VALIDATION_AUDIT_2026-12-19.md`, que identifica y clasifica las fuentes públicas AEMET, MITECO ERHIN, CHE-SAIH, ERA5-Land, CERRA y Copernicus CLMS. La auditoría distingue datos observados, reanálisis, productos satelitales y productos hidrológicos modelados, y registra las condiciones de acceso/licencia y las variables que cada fuente puede validar.

Esta ampliación no modifica las métricas: no se ha descargado una nueva serie bruta de observaciones independiente, no se ha recibido autorización de Aramón y no se ha ejecutado un backtest nuevo. Por tanto, MAE, RMSE, ROS precision/recall/FPR y los gates científicos permanecen N/D o BLOCKED. La disponibilidad pública de un catálogo o servicio no se considera equivalente a una descarga verificable.


## LIVE-ARAMON: estado operativo de dos estaciones — 19-12-2026

Este alcance no sustituye el informe científico del motor de nieve. La auditoría legal y de producto está en `SOURCES.md`, `DATA_CONTRACTS.md` y `ALERTS.md`.

| Comprobación | Estado | Evidencia actual |
|---|---|---|
| Parte oficial Aramón | BLOCKED | URL pública identificada; licencia de extracción/almacenamiento comercial no acreditada. Solo enlace. |
| Pistas/remontes Formigal y Panticosa | BLOCKED | No existe fuente con licencia comercial acreditada para integrar sus estados en este piloto. |
| Webcams | LINK_ONLY | No se ha acreditado derecho de embedding/copia; solo enlace. |
| AEMET estación + montaña | PARTIAL | Adaptadores añadidos para observaciones horarias de Formigal-Sarrios (9445L) y Panticosa-Petrosos (9451F), boletín nivológico de 24 h y predicción regional diaria. CI, ingesta real y frescura aún no verificados. |
| ECMWF Open Data | PARTIAL | CC BY 4.0 comercial permitido; persistencia NWP en producción sigue bloqueada por schema/migración. |
| Open-Meteo Free | BLOCKED | Términos prohíben uso comercial. No usar para producto piloto. |
| Sentinel/CLMS | PARTIAL | Licencia comercial abierta con atribución; catálogo y discovery existentes, pero descarga/QA raster no acreditados como pipeline live completo. |
| Histórico 7 días | BLOCKED | Snapshot store actual no equivale a historial append-only de cada cambio operativo. |
| Alertas panel/email | BLOCKED | No hay motor persistente deduplicado y proveedor email verificado para este alcance. |
| Exportación CSV de estado | PARTIAL | Endpoint `/api/pilot/live-aramon.csv` y enlace de UI añadidos en PR #188; CI y descarga/reapertura aún no verificados. |\n| Exportación PDF de estado | PARTIAL | Endpoint `/api/pilot/live-aramon.pdf` con ReportLab y enlace de UI añadidos; CI y descarga/reapertura aún no verificados. |

## Latencia, cobertura y discrepancias

- Latencia publicación→ingesta: **N/D**. AEMET expone fecha/validez en algunos productos, pero no se ha ejecutado una serie cronometrada de al menos 10 capturas.
- Cobertura de pistas/remontes: **N/D**. No existe inventario autorizado completo que pueda usarse como denominador ni un feed autorizado con estados actuales.
- Discrepancias contra el parte oficial: **N/D**. No se han ejecutado 10 comparaciones independientes con datos Aramón autorizados.
- Alertas duplicadas: **N/D**. No se ha ejecutado la prueba idempotente 10x.
- Forecast horario: **N/D para la vía AEMET montaña**, que publica predicción regional diaria. Open-Meteo Free queda excluido por licencia.

No se sustituyen estos resultados por 0, por fixtures sintéticos ni por el número de elementos del catálogo local.


## DATA-PIPELINE — resultado reproducible (19-12-2026)

**STATUS: BLOCKED. DECISION: NO-GO.** No se ha añadido ningún dato bruto en esta rama.

- Raw files admitidos: 0.
- Raw checksums verificados: 0.
- Observaciones normalizadas: 0.
- Pares forecast/observation elegibles: 0.
- Temporadas independientes de holdout: 0.
- MAE/RMSE/bias: no calculables.
- ROS precision/recall/false positives/Brier: no calculables.

El manifiesto de adquisición ERHIN existente registra 243 elementos, pero el inventario no contiene los bytes originales en Git y mezcla documentos, informes derivados, productos modelados y cartografía. La serie de campaña 2013/14 descrita en el gate científico tiene 44 registros (38 legibles) en 22 sitios y dos fechas; no equivale a una serie continua de una temporada.

Se añade el ejecutable `backend/app/data_to_validation.py` y pruebas `backend/tests/test_data_to_validation.py`. El evaluador verifica SHA-256/procedencia, conserva missing, separa forecast/observation, hace holdout temporal, compara modelo/persistencia/climatología y calcula métricas ROS solo con etiquetas observadas emparejadas. Los datos sintéticos existen exclusivamente dentro de fixtures de test; no se usan como resultados.

La plantilla `data/normalized/observations.csv` contiene solo cabecera. `data/raw/manifest.json` está vacío y declara `BLOCKED_NO_RAW_FILES`. El informe no contiene gráficos de series/errores porque no existe una serie elegible que graficar.


El evaluador ejecutable también calcula un resumen de fiabilidad en 10 intervalos y expected calibration error (ECE) cuando hay probabilidades ROS emparejadas. La puerta GO exige al menos dos temporadas previas para entrenamiento y que el MAE del modelo sea estrictamente inferior al de persistencia o climatología en el mismo conjunto de casos. No hay datos para evaluar estas condiciones en este corte.


### Controles adicionales del evaluador DATA-PIPELINE

- La tabla normalizada exige source_type: in_situ_observation, operator_observation, reanalysis, satellite_derived, forecast o model_output.
- ERA5-Land/CERRA y CLMS no se admiten como observaciones de terreno para calcular MAE de espesor. Los pares requieren un proveedor de predicción distinto del proveedor de la observación in situ/operativa.
- Persistencia y climatología solo pueden usar registros que ya estuvieran disponibles por retrieved_at en el instante de emisión del pronóstico; esto evita look-ahead por ingesta tardía.
- Si falta un checksum, falla la licencia comercial, hay una ruta raw insegura o la procedencia no coincide con el manifiesto, el evaluador bloquea el cálculo de métricas.
- La cobertura calculada en el corte actual es: 0 filas, 0 estaciones, sin cobertura temporal ni coordenadas disponibles. No se generan gráficos porque no hay pares independientes emparejados. Cuando existan pares, el CLI genera dos SVG: serie observada/modelo/baselines y errores absolutos.
- Se añadieron pruebas sintéticas para comprobar estas reglas, incluida la exclusión de reanálisis, fuentes idénticas y datos recuperados después del issue time. Son pruebas de software, no evidencia de rendimiento del modelo.



### Experimento auxiliar: CERRA–ERHIN, acumulación anual publicada (17-12-2026)

Este experimento sí produjo métricas fuera de muestra, pero **no valida el predictor de espesor diario de NIEVE**.

**Datos y alcance**
- 10 telenivómetros ERHIN; años hidrológicos 2008–2013; 60 agregados estación-año.
- Variable objetivo: acumulación anual de nieve publicada (cm), derivada de observaciones diarias de profundidad a las 23:45. No es una serie bruta de 15 minutos ni espesor diario.
- La publicación informa que algunos huecos fueron completados por sus autores mediante regresión lineal con telenivómetros cercanos; N008 se excluyó por más del 25 % de huecos.
- El artículo está bajo CC BY 4.0 según la política editorial de la revista; la licencia cubre estos agregados publicados con atribución, no concede automáticamente derechos sobre otras series brutas ERHIN/CHE.
- Datos fuente: data/erhin_published_annual_accumulation_2008_2013.json. Resultado y checksums del experimento: data/validation/cerra_erhin_annual_accumulation_probe.json.

**Baseline frente a CERRA**
| Split | n | Baseline MAE | CERRA bruto MAE | CERRA multivariante MAE |
|---|---:|---:|---:|---:|
| Temporal OOS (2012–2013) | 20 | 185,083 cm | 161,512 cm | 148,941 cm |
| Espacial leave-one-station-out | 60 baseline / 50 multivariante | 184,393 cm | 150,074 cm | 120,140 cm |
| Combinado estación+año OOS (2012–2013) | 20 | 222,050 cm | 161,512 cm | 166,212 cm |

En el split temporal, el modelo multivariante mejora la MAE del baseline en 36,142 cm, pero mantiene un bias de −100,381 cm y RMSE de 176,627 cm. En el split combinado, la MAE multivariante (166,212 cm) es 4,700 cm peor que CERRA bruto (161,512 cm), aunque mejor que el baseline (222,050 cm). El split espacial multivariante tiene n=50 frente a n=60 del baseline y no es una comparación de igual muestra; además usa observaciones del mismo año en otras estaciones, no es un pronóstico anticipado.

**Interpretación y exclusiones**
- CERRA aporta reanálisis del mismo año objetivo; no son ciclos de predicción archivados emitidos antes de la temporada. Es un hindcast/diagnóstico, no skill de forecast operativo.
- El objetivo es acumulación anual, no espesor diario, densidad, SWE, fusión, ROS ni estado de pistas.
- El modelo de este experimento es una regresión multivariante sobre CERRA; no es el motor físico de NIEVE.
- Por tanto, este resultado no se incorpora al backtest principal ni permite declarar el predictor validado.

**Probes de fuentes**
- CHE-SAIH N003 Canal Roya y N004 Bachimaña: UNAVAILABLE; 0 observaciones, 0 valores no nulos, 0 estadísticas históricas; 0 endpoints candidatos.
- ERHIN georreferenciado: 3 servicios WMS disponibles, 2 features consultadas, 0 puntos elegibles, 44 registros sin emparejamiento o excluidos. GML no descargado: robots.txt no verificable.
- CERRA punto diario: NO_VALID_CANDIDATE_SAMPLES para N001 y N004.
- Evidencia reproducible: data/validation/saih_public_history_probe.json y data/validation/erhin_georef_probe.json.

