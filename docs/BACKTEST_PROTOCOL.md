# Protocolo de backtest — Fase 5

## Estado de ejecución

**AUSENTE / NO VERIFICADO.** No se ejecuta backtest con el material disponible en este corte. No hay un archivo histórico de predicciones del motor 0.6.1 con entradas meteorológicas originales y marcas temporales reproducibles; tampoco hay series descargadas y validadas de ERA5-Land, estaciones públicas emparejables ni máscaras Sentinel-2 procesadas. No se fabrican temporadas ni se reconstruyen predicciones desde resúmenes.

## Preguntas evaluables y referencias

| Dominio | Referencia | Variable contrastable | Naturaleza |
|---|---|---|---|
| Meteorología | ERA5-Land | Temperatura 2 m, precipitación, nieve/SWE del reanálisis cuando exista | Reanálisis/modelo, no observación de campo |
| Estaciones públicas | AEMET / SAIH / Météo-France | Temperatura, precipitación y variables nivológicas publicadas | Medida instrumental o producto publicado; validar metadatos de cada estación |
| Cobertura de nieve | Sentinel-2 L2A | Nieve/no nieve o fracción de cobertura tras máscara de nubes/sombras | Observación satelital derivada; no mide espesor ni SWE |
| Línea base | NivoFusion 0.6.1 | Salida del modelo archivada antes de incorporar capas | MODELADO |

ERA5-Land no se tratará como verdad-terreno. Sus resultados se informarán en un bloque separado de las comparaciones con estaciones instrumentales.

## Diseño temporal

1. Reunir al menos dos temporadas completas con predicciones archivadas y observaciones sincronizadas; no inferirlas de forecasts actuales.
2. Congelar la versión 0.6.1 como línea base. Registrar el hash de cada entrada, salida, configuración y fuente.
3. Reservar la última temporada completa como test temporal final. Las temporadas anteriores solo podrán usarse para calibración/desarrollo.
4. No mezclar timestamps de validez con timestamps de descarga/captura. Toda comparación usa valid_at en UTC y tolerancia temporal predefinida.
5. Estratificar por bandas de altitud y orientación solo cuando ambas variables procedan de geometría/MDT verificados. Los proxies del catálogo no sirven para estratificar.
6. Reportar por separado cada estación, macizo, variable, horizonte y fuente. No agregar referencias heterogéneas como si fueran medidas equivalentes.

## Métricas

Para variables continuas, con pares válidos y observado y estimado:

- Sesgo: media de estimado menos observado.
- MAE: media del valor absoluto del error.
- RMSE: raíz de la media del error al cuadrado.
- Correlación de Pearson, si la varianza permite calcularla.
- Cobertura empírica de intervalos P10–P90, cuando existan predicciones por ensemble.

Para nieve/no nieve: precisión, exhaustividad y F1; además de matriz de confusión y prevalencia. Para Sentinel-2, calcular el porcentaje de fechas sin imagen válida usando cobertura local, máscara de nubes/sombras y umbral de píxeles válidos fijado antes del análisis.

Los intervalos de confianza del 95 % se estimarán mediante bootstrap por bloques temporales, no por muestreo independiente de horas. Semilla, longitud de bloque y número de réplicas se fijarán en el manifiesto del experimento antes de evaluar el test final.

## Admisión de capas

Una capa solo podrá entrar en el modelo si mejora la métrica primaria fuera de muestra respecto a la línea base 0.6.1 y los intervalos de incertidumbre muestran una mejora relevante, sin fuga temporal. Se documentarán las capas admitidas y rechazadas, el motivo, la cobertura de datos y el análisis de sensibilidad. Los resultados siguen siendo MODELADOS; no constituyen precisión operativa.

## Esquema mínimo de datos

- Predicción: modelo/commit, estación, pista o celda, variable, unidad, horizonte, issued_at, valid_at, valor y límites del ensemble.
- Observación: proveedor, identificador estable, ubicación, variable, unidad, observed_at, valid_at, método, control de calidad, licencia y SHA-256 del payload original.
- Satélite: producto/colección, item ID, fecha, CRS, resolución, bbox, porcentaje de nubes de escena y máscara local válida, fracción de píxeles válidos y SHA-256 del raster/asset.
- Geografía: geometría validada, CRS, datum, fuente y fecha de vigencia.

Los valores ausentes permanecen nulos. No se interpolan datos para crear pares de evaluación ni se convierten píxeles DEM/GPS en espesor o densidad.
