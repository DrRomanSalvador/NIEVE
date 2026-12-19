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
