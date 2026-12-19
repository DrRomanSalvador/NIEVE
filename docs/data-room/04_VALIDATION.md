# Validación — resultado y backtest disponible

## Predictor principal NIEVE

**NO VALIDADO.** No existe conjunto de test independiente elegible con mediciones brutas alineadas temporal y espacialmente para profundidad/SWE en Formigal y Panticosa. No hay etiquetas ROS verificadas para calcular precisión o recall.

| Métrica principal | Resultado |
|---|---|
| MAE espesor (cm) | N/D — sin pares independientes elegibles |
| RMSE espesor (cm) | N/D |
| Bias (cm) | N/D |
| ROS precision | N/D — sin etiquetas observadas |
| ROS recall | N/D |
| Baseline persistencia | No ejecutado sobre dataset elegible |
| Baseline climatología | No ejecutado sobre dataset elegible |
| Cobertura del test | N/D |

## Experimento auxiliar registrado en PR #190

La descripción de PR #190 (rama no fusionada) informa un experimento de hindcast de acumulación anual usando agregados publicados ERHIN y features de reanálisis CERRA. No es el predictor NIEVE, no es profundidad diaria, no es forecast operativo y no debe presentarse como validación del producto.

- Test temporal OOS comunicado: n=20; MAE multivariable 148,941 cm frente a baseline 185,083 cm; bias -100,381 cm.
- Resultado combinado comunicado: MAE 166,212 cm frente a baseline 222,050 cm, pero 4,700 cm peor que CERRA bruto.
- El experimento utiliza agregados anuales publicados; no sustituye las series brutas de ERHIN/CHE ni ground truth local. La propia PR indica que no hay ficheros raw con permiso de validación en esa rama y que las métricas primarias no son calculables.
- Estos resultados no han sido re-ejecutados de forma independiente en esta rama ni se han verificado aquí sus artefactos completos.

## Conclusión

No se declara backtest válido del predictor principal. No se asigna skill, calibración ni precisión ROS. El paso necesario es adquirir datasets independientes con permiso de validación y derechos comerciales, fijar un split por temporadas y ejecutar persistencia y climatología en los mismos timestamps/casos.
