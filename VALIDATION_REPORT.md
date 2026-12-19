# Informe de validación — NIEVE

**Fecha de corte documental:** 19-12-2026  
**Estado global:** BLOCKED — NO VALIDADO PARA EL ÁMBITO DEL PILOTO  
**Ámbito propuesto:** Formigal-Sarrios, temporada 2025/26; no se ha recibido un dataset de cliente que permita evaluarlo.

## 1. Resultado ejecutivo

El pipeline de backtest independiente está implementado, pero el último informe guardado en el repositorio (17-12-2026) devuelve NO_EVALUABLE, con **0 pares compatibles**. No hay forecast histórico archivado y emparejado con observaciones independientes elegibles. La calibración y la evaluación OOS sellada siguen bloqueadas.

No se han calculado métricas válidas de NIEVE para profundidad de nieve en Formigal-Sarrios ni para ROS. Por tanto, no se declara precisión, recall, tasa de falsos positivos, MAE o RMSE del modelo NIEVE para ese ámbito.

## 2. Evidencia cuantitativa existente — no equivale a validación del predictor

Existe un benchmark reproducible de acumulación anual de nieve ERHIN, usando una tabla publicada de 10 telenivómetros y seis años (2008–2013). Su variable objetivo son agregados anuales de acumulación de nevada en cm; no es espesor máximo, SWE, estado del manto ni profundidad por pista.

| Evaluación de referencia | N | MAE | RMSE | Sesgo |
|---|---:|---:|---:|---:|
| Temporal rolling-origin, holdout 2012–2013 | 20 | 185,083 cm | 215,731 cm | −185,083 cm |
| Espacial leave-one-station-out | 60 | 184,393 cm | 220,844 cm | +6,486 cm |
| Combinado espacio-temporal | 20 | 222,050 cm | 276,796 cm | −176,465 cm |

Estos resultados pertenecen a baselines de acumulación anual publicados. La interpolación espacial usa estaciones de otros puntos en el mismo año y no es una previsión disponible por adelantado. No validan el modelo físico de NIEVE ni permiten inferir habilidad para espesor, SWE, fusión, ROS o estado de pistas.

## 3. Estado del backtest independiente

| Puerta | Estado | Evidencia |
|---|---|---|
| Pipeline y tests | IMPLEMENTED | Código y tests en scripts/independent_backtest/ |
| Datos reales listos | BLOCKED | 0 pares; mínimo de admisión interno: 30 pares en al menos 3 estaciones |
| Backtest pre-calibración | BLOCKED | Sin forecast histórico emparejado |
| Calibración | BLOCKED | No se ha ajustado con train real |
| Holdout OOS sellado | BLOCKED | No existe holdout elegible congelado |
| Validado para alcance | BLOCKED | Depende de OOS sellado |

El mínimo 30 pares/3 estaciones es una regla de admisión técnica del pipeline, no una justificación formal de potencia estadística ni garantía de suficiencia para un uso concreto.

## 4. Métricas que se calcularán con datos de cliente

- **Profundidad de nieve:** N emparejado, faltantes, sesgo, MAE y RMSE en cm, desglosados por horizonte y soporte si el tamaño muestral lo permite.
- **ROS:** matriz TP/FP/FN/TN; precisión = TP/(TP+FP), recall = TP/(TP+FN), falsos positivos = FP/(FP+TN). Se publicarán denominadores y prevalencia; si no hay etiquetas independientes y definición de evento, NOT_EVALUABLE.
- **Baselines:** persistencia y climatología, sobre exactamente las mismas observaciones, claves temporales y pares que el modelo.
- **Calibración:** solo después de evaluación pre-calibración, en train/validation; nunca sobre el holdout sellado.
- **Incertidumbre:** no se publicarán intervalos como calibrados sin evaluación de cobertura y anchura en OOS.

## 5. Limitaciones y no-predicciones

El benchmark ERHIN anual no es una serie de profundidad de nieve por hora/día. Los registros de campaña ERHIN 2013/14 del repositorio (44 filas, 38 medidas, 6 sin lectura, 22 sitios y dos fechas) carecen de coordenadas verificadas para joins de estación; su estado se mantiene provisional. El inventario GIS de estaciones/pértigas localiza instrumentos, pero no crea observaciones. Los ciclos recientes de ECMWF no constituyen un archivo multitemporada de forecasts emitidos. Reanálisis CERRA/ERA5 no se tratarán como forecasts históricos ni como observaciones independientes.

NIEVE no predice apertura oficial, seguridad, peligro de aludes, transitabilidad ni decisiones del operador. No se atribuye profundidad de nieve por pista a datos de estación o de sector.

## 6. Decisión

**No existe validación empírica del predictor para el piloto propuesto.** La puerta de modelo permanece BLOCKED hasta recibir datos autorizados, construir pares compatibles y completar la evaluación preregistrada. Si no se alcanza la suficiencia de datos, el entregable será un informe de no evaluabilidad y un plan de adquisición, no una declaración de precisión.
