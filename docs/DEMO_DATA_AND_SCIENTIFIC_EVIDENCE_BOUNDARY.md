# Separación entre datos de demostración y evidencia predictiva

**Regla de producto:** los datos sintéticos pueden enriquecer la demostración de NIEVE, pero no pueden aumentar artificialmente el tamaño muestral científico ni demostrar capacidad predictiva.

## Uso permitido de datos sintéticos

- Escenarios de interfaz para mostrar cambios meteorológicos y nivológicos hipotéticos.
- Pruebas de contratos, esquemas, visualización y recorridos completos del sistema.
- Pruebas de robustez, valores ausentes, sensores defectuosos y fallos de proveedores, siempre marcados como simulados.
- Ensayos de carga y pruebas de regresión.

Todo registro sintético debe llevar la etiqueta `SIMULATED_NOT_OBSERVED`, un identificador de escenario reproducible y una semilla/versionado cuando se genere aleatoriamente. Debe permanecer en un namespace o artefacto separado de los datos observados.

## Usos prohibidos

Los registros sintéticos no se admiten como etiquetas de entrenamiento del predictor operativo, objetivos para calibración física o estadística, observaciones en un backtest, verdad de terreno para validación temporal o espacial, ni evidencia para afirmar skill, ahorro, precisión o disponibilidad comercial.

No se permite que el fallback de producción sustituya silenciosamente una previsión ausente por una trayectoria sintética.

## Enriquecimiento paralelo con datos reales

La vía científica debe ingerir por separado previsiones archivadas conservando modelo, ciclo de inicialización, lead time, miembro y hora válida; observaciones independientes con timestamp, variable, unidad, soporte espacial, QC, procedencia y licencia; y topografía/cobertura satelital con sus propias variables y máscaras de calidad.

La coincidencia forecast-observation se realiza por variable, unidad, hora válida y soporte espacial preregistrado. Profundidad, SWE y fracción de cobertura no son intercambiables. Reanálisis y productos modelados se mantienen como referencias modeladas, nunca como observaciones independientes.

## Análisis estadístico

Se comparan exactamente los mismos casos y observaciones frente a persistencia, climatología estacional y NWP sin calibrar. El ajuste se realiza únicamente en train. Se congelan antes de evaluar los cortes temporales y espaciales, agrupando por temporada, estación, tormenta y ciclo para evitar fuga.

Como mínimo se informan N emparejado, faltantes, cobertura, sesgo, MAE, RMSE y skill frente a referencias; CRPS y métricas probabilísticas cuando existan distribuciones o probabilidades válidas; cobertura y anchura de intervalos para incertidumbre. Se reportan resultados separados por Formigal/Panticosa, variable, cota y horizonte cuando el tamaño muestral lo permita. La falta de suficientes casos devuelve `INSUFFICIENT_DATA`, nunca un cero ni un resultado sintético.

## Interpretación comercial

La demo puede estar completa y visualmente rica mientras el predictor científico sigue en validación. Cada salida debe identificar si procede de observación, previsión numérica, producto modelado, estimación calibrada o escenario sintético. No se puede presentar una simulación como pronóstico operativo.