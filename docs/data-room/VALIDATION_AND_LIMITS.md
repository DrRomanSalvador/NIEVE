# Validación estadística y límites

**Dictamen actual: VALIDACIÓN PENDIENTE.** No se publican métricas de skill del predictor local mientras no exista un dataset independiente, coincidente y auditable.

## Diseño exigido

- Partición temporal por temporadas con forward chaining; no split aleatorio.
- Holdout final bloqueado antes de ajustar hiperparámetros.
- Comparar exactamente los mismos casos y observaciones frente a persistencia, climatología, forecast bruto y modelo NIEVE.
- Registrar N, cobertura, missingness, lead time, estación, cota, orientación, temporada y soporte espacial.
- Separar datos observados de NWP, satélite y reanálisis.
- Versionar código, configuración, dataset, manifiesto y hashes.

## Métricas que solo se calculan cuando corresponden

| Variable/tarea | Métricas |
|---|---|
| Espesor de nieve | MAE, RMSE, bias |
| SWE | MAE, RMSE, bias |
| Forecast probabilístico | CRPS, Brier score, reliability diagram, cobertura y anchura de intervalos |
| ROS/eventos | Precision, recall, F1, ROC AUC, Brier; solo con etiquetas independientes y definición congelada |

No calcular ROC AUC si una partición no contiene ambas clases. No calcular CRPS sin distribución predictiva válida. No calcular ROS sin etiquetas reales verificadas. No usar satélite SWE regional o reanálisis como verdad de campo sin justificar independencia y soporte.

## Baselines

1. Persistencia observacional.
2. Climatología por estación/temporada y lead.
3. Forecast meteorológico bruto cuando exista observación compatible.
4. NIEVE, evaluado sobre idénticos timestamps y casos.

## Estado de evidencia encontrado

El checkpoint científico del repositorio clasifica el predictor como no validado para el ámbito local. Los calibradores probados con fixtures no acreditan calibración real. El histórico ERHIN y los resúmenes SAIH descritos en el README no constituyen una serie independiente suficiente de observaciones coincidentes para validar el motor y todos sus horizontes.

## Política de publicación

- Si no existe dataset independiente: `VALIDATION_PENDING`.
- Si una fuente no responde: `UNAVAILABLE` o `NO_VERIFICABLE`, no cero.
- Si hay datos sintéticos: `SIMULATED_NOT_OBSERVED`.
- Si la cobertura temporal/espacial es insuficiente: mostrar el N y la limitación.
- No afirmar precisión, calibración, seguridad, apertura de pistas o ROS operativo sin el gate correspondiente.
