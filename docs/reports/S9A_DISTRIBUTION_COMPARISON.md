# S9a — Informe de distribución y comparación

Estado: AUSENTE / NO VERIFICADO
Fecha de revisión: 2026-12-14
Rama: feat/s9b-offline-map-s9cd-anchor

## Resultado

No se ha podido repetir de forma válida el informe de distribución solicitado ni comparar sus resultados con la versión anterior.

## Evidencia disponible

- La búsqueda de archivos y referencias del repositorio para "S9a", "alert distribution", "distribution saturation" y "222 records" no localizó un informe S9a ni un artefacto de distribución reproducible.
- El endpoint /api/alerts calcula registros a partir de las predicciones y su llamada persiste predicciones. No se ha llamado a ese endpoint de producción para generar una muestra nueva.
- La suite de CI usa fixtures sintéticos para E2E; esos datos no son una distribución observada de producción ni sustituyen la muestra S9a.
- No hay dataset no productivo versionado con el que reproducir la distribución histórica.

## Comparación

- Baseline S9a: AUSENTE / NO VERIFICADO.
- Distribución posterior a S9e: AUSENTE / NO VERIFICADO.
- Saturación por diseño: NO DETERMINADA.
- Cambio en la saturación: NO DETERMINADO.

No se concluye que exista ni que no exista saturación. Los cortes de presentación de ADR-S9F-001 son etiquetas de UI; no se han derivado de una distribución S9a ni modifican umbrales del motor.

## Bloqueo

BLOCKED_MISSING_S9A_BASELINE_AND_NONPRODUCTION_DATASET.

Para completar una comparación reproducible se necesita recuperar el informe/artefacto S9a original o disponer de un conjunto de predicciones no productivo, versionado y con procedencia. No se consultará producción para generar ese conjunto.
