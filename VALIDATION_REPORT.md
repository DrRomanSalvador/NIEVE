# VALIDATION REPORT — NIEVE

**Corte:** 2026-12-19  
**Baseline:** `280ce77601d9e4aaab37ad70ed7f040da4445abc`  
**Estado:** **NO VALIDADO** para predicción de espesor/SWE o ROS.

## Datos primarios

La descripción de PR #190 (abierta y no fusionada al corte) declara que su rama no dispone de archivos brutos con permiso de validación: `data/raw/manifest.json` vacío y `data/normalized/observations.csv` solo con cabecera. Esto es una declaración de la PR, no una inspección de datos fusionados en el baseline 280ce776.

El README del baseline ya declara que el motor es experimental/no calibrado y que no existe backtest independiente suficiente. Los datos de reanálisis y satélite no son etiquetas de ground truth in situ.

## Métricas primarias

| Métrica | Resultado |
|---|---|
| MAE espesor | N/D — sin pares independientes elegibles |
| RMSE espesor | N/D — sin pares independientes elegibles |
| Bias espesor | N/D — sin pares independientes elegibles |
| Precision ROS | N/D — sin etiquetas independientes |
| Recall ROS | N/D — sin etiquetas independientes |
| Baseline persistencia | No ejecutable |
| Climatología temporal | No ejecutable |

No se trasladan métricas del experimento auxiliar anual CERRA/ERHIN al predictor NIEVE: ese experimento no representa forecast diario de espesor ni valida el modelo del producto.

## Protocolo requerido

- Congelar el protocolo antes de abrir el test.
- Separar temporadas completas; no split aleatorio.
- Entrenar solo con datos disponibles antes de la fecha de emisión (sin look-ahead).
- Comparar contra persistencia y climatología calculada solo con train.
- Medir MAE, RMSE y bias en cm; para ROS, precision, recall, falsos positivos y calibración si existen etiquetas.
- Informar N, cobertura, QC, estación, cota, horizonte, temporada y exclusiones.
- Publicar resultados solo si se reproducen desde los datos originales con hashes y licencias.

**Conclusión:** no hay base para declarar skill predictivo ni elevar la valoración por validación científica.
