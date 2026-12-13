# NivoFusion-Pyrenees — deck de 8 diapositivas

## 1. El reto operativo de la información fragmentada
Las previsiones, los partes de nieve, la geometría de pistas y las observaciones operativas pueden tener escalas, frecuencias y procedencias diferentes. Revisar escenarios exige saber qué dato se utilizó, cuándo se capturó y qué falta.

**Mensaje:** construir una vista trazable para explorar escenarios; no automatizar decisiones de estación.

## 2. Qué es NivoFusion-Pyrenees
Prototipo de exploración de escenarios meteorológicos y nivológicos simplificados para Formigal y Panticosa. Combina previsión horaria, catálogo sectorial, ensemble Monte Carlo e interfaz temporal.

**Estado:** código 0.6.1 desplegado; /api/health devuelve HTTP 200. La persistencia aparece en estado inicial degraded/waiting_for_postgis, con last_checked_at nulo; esto no prueba fallo ni disponibilidad de PostGIS. La readiness real de la base de producción no está verificada. E2E local con PostGIS aprobado. Validación científica y de datos reales pendiente.

## 3. Qué hace
- Presenta cinco horizontes discretos.
- Calcula indicadores experimentales de continuidad física y cribado ROS.
- Muestra la procedencia meteorológica y la identidad de cada captura.
- Diferencia los datos sintéticos, la previsión externa y la observación sectorial utilizable.
- Expone datos ausentes y geometría no verificada en vez de rellenarlos.

## 4. Qué NO hace
- No predice ni autoriza apertura/cierre de pistas.
- No es un sistema de seguridad ni de peligro de aludes.
- No sustituye observaciones, partes oficiales ni criterio profesional.
- No dispone todavía de geometría validada por pista, DEM integrado o calibración con mediciones independientes.
- No ha demostrado superioridad frente a sistemas existentes.

## 5. Trazabilidad meteorológica
El contenido meteorológico se identifica con un SHA-256 canónico; cada captura tiene un capture_id propio. La hora de captura (ingested_at/fetched_at) se distingue de la hora de referencia del pronóstico (snapshot_at). La interfaz muestra el estado de procedencia y limita las interpretaciones cuando faltan datos.

**Límite:** trazabilidad de una previsión no equivale a validación de la previsión.

## 6. Piloto de 4–8 semanas en modo sombra
- Preparación de fuentes, permisos y protocolo.
- Ingesta y control de calidad de geometrías y observaciones.
- Ejecución paralela sin intervención en decisiones operativas.
- Comparación de escenarios con observaciones independientes.
- Evaluación conjunta de discrepancias, cobertura y utilidad.

## 7. Entregables y criterios de éxito
**Entregables:** inventario de datos; trazabilidad de capturas; informe de cobertura; análisis de acuerdo por pista/sector/horizonte; registro de discrepancias; recomendación final.

**Métricas acordadas antes del piloto:** tasa de emparejamiento temporal, completitud, acuerdo entre categorías/rangos, sesgo y error absoluto cuando la variable sea comparable, y frecuencia de estados no disponibles.

No se promete precisión ni se fijan umbrales sin línea base y acuerdo con la estación.

## 8. Decisión solicitada
Acordar un piloto de evaluación en modo sombra, acceso a datos con licencia y responsables técnicos de ambas partes.

**Condición de uso:** todas las salidas son experimentales y de cribado. No aptas para decisiones de seguridad, apertura/cierre o explotación de remontes y pistas.
