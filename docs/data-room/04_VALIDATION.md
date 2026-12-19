# Validación — estado

**Resultado: NO VALIDADO para forecast de espesor/SWE ni ROS.**

La PR #190 declara:
- `data/raw/manifest.json` vacío para datos primarios con permiso de validación.
- `data/normalized/observations.csv` solo contiene cabecera.
- No hay pares independientes suficientes para calcular métricas primarias del predictor.
- Los datos de reanálisis/satélite se excluyen como etiquetas de ground truth in situ.

El experimento auxiliar CERRA/ERHIN de acumulación anual publicado no es un backtest diario de profundidad de nieve ni valida el predictor NIEVE. No usar sus métricas como skill del producto.

MAE, RMSE, bias de espesor y precision/recall ROS: **N/D — no calculables con el dataset primario actual**. Split temporal por temporada, persistencia y climatología quedan definidos como gate, no como resultado.
