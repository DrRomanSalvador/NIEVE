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


## Adenda VALUATION-UP — evidencia de backtest revisada (19-12-2026)

### Predictor principal NIEVE

**BLOCKED / NOT VALIDATED.** No se ha recibido un conjunto independiente, con permiso de validación y mediciones brutas repetidas de espesor/SWE para Formigal/Panticosa. ROS no dispone de etiquetas observadas elegibles. Por tanto MAE, RMSE, bias, precision y recall del predictor principal permanecen N/D. No se ha ejecutado un backtest nuevo sobre el predictor principal en esta intervención.

### Experimento auxiliar descrito en PR #190 (no fusionada)

La descripción de PR #190 comunica un diagnóstico temporal/espacial OOS sobre acumulación anual publicada ERHIN y variables CERRA: temporal OOS n=20, MAE multivariable 148,941 cm frente a baseline 185,083 cm, bias -100,381 cm; resultado combinado n=60, MAE 166,212 cm frente a baseline 222,050 cm, pero 4,700 cm peor que CERRA bruto. Es un hindcast de acumulación anual con reanálisis, no forecast diario de espesor, no el predictor NIEVE, no validación de ROS y no ground truth operativo de pistas. Los ficheros raw con permiso de validación no fueron adquiridos en esa rama y los resultados no se han re-ejecutado aquí. No se usan para elevar la valoración.

### Decisión

El único resultado científicamente defendible para el predictor principal es NOT EVALUABLE con el dataset actual. El próximo backtest deberá separar temporadas, usar solo observaciones independientes autorizadas, prevenir look-ahead y comparar predictor/persistencia/climatología sobre los mismos casos.
