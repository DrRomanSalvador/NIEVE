# P1 — métricas de precipitación, cobertura y calibración probabilística

## Métricas añadidas

- Precipitación: error continuo sobre todos los pares válidos; detección de ocurrencia con umbral explícito; error de intensidad condicionado a casos observados con precipitación. Los faltantes se contabilizan y no se imputan.
- Cobertura nival: matriz de confusión, precisión, recall, F1 e IoU calculados desde fracciones observadas y previstas con umbral explícito. No representa espesor ni SWE.
- Calibración de probabilidad de pérdida de nieve: regresión isotónica PAVA ajustada exclusivamente con filas de entrenamiento, identificador de dataset y case IDs únicos. El aplicador exige un dataset de evaluación distinto y rechaza solapamiento de casos.
- Diagnóstico de calibración en evaluación: Brier, Brier skill frente a climatología, ECE y tabla de fiabilidad por intervalos.

## Restricciones

- El valor por defecto de muestra mínima para ajustar isotónica es 30 pares; ambos resultados (evento/no evento) deben estar representados.
- La calibración no entrena ni modifica el motor físico de NIEVE.
- No se ajustan umbrales de eventos con el conjunto de test.
- Los métricos no se publican como precisión predictiva hasta ejecutarse sobre observaciones reales independientes con particiones temporales/espaciales congeladas.
- Una calibración de probabilidad no equivale a calibrar temperatura, precipitación, SWE o espesor.

## Evidencia

Las pruebas unitarias verifican cálculo, monotonicidad PAVA, separación de datasets y rechazo de leakage. Son pruebas del código con fixtures; no son calibración empírica del producto.

## Calibración continua estratificada

Se añade un calibrador de sesgo por estrato (por ejemplo, banda altitudinal × horizonte):
- Temperatura y otras variables continuas: corrección aditiva por sesgo medio.
- Precipitación no negativa: corrección multiplicativa por razón de sumas observadas/previstas.
- Cada estrato exige el mínimo de muestras; los estratos insuficientes no se extrapolan.
- Ajuste solo con entrenamiento; aplicación exige dataset de evaluación distinto y case IDs sin solapamiento.
- Si no existe estrato coincidente, el valor calibrado queda ausente; no se sustituye por cero ni por un promedio global.

Estos calibradores implementan métodos estadísticos sencillos y auditables. No han sido ajustados sobre observaciones reales de Formigal/Panticosa y no alteran el motor físico.
