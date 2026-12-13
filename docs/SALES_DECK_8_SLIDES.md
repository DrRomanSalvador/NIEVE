# NivoFusion-Pyrenees — deck de 8 diapositivas

## 1. El problema: datos operativos fragmentados
Las previsiones meteorológicas, los partes de nieve, el catálogo de pistas y las observaciones de estación tienen escalas, frecuencias y procedencias distintas.

**Propuesta:** una vista trazable para explorar escenarios y registrar qué dato se utilizó, cuándo se capturó y qué falta. No automatiza decisiones operativas.

## 2. Qué es NivoFusion-Pyrenees
Prototipo experimental de exploración de escenarios meteorológicos y nivológicos simplificados para Formigal y Panticosa. Combina previsión horaria, catálogo sectorial, ensemble Monte Carlo y un visor temporal.

**Estado de software:** versión 0.6.1; el código incluye API FastAPI, visor web y persistencia PostgreSQL/PostGIS.

## 3. Qué hace hoy
- Presenta cinco horizontes discretos: 24 h, 48 h, 72 h, 7 días y 14 días.
- Calcula indicadores modelados de continuidad física y cribado ROS.
- Muestra procedencia meteorológica, identidad de captura y estado de disponibilidad.
- Distingue previsión externa, datos sintéticos y observación sectorial.
- Expone datos ausentes y geometría no verificada en vez de rellenarlos.

## 4. Qué NO hace
- No predice ni autoriza la apertura o cierre de pistas.
- No es un sistema de seguridad, peligro de aludes ni estabilidad del manto.
- No sustituye observaciones, partes oficiales ni criterio profesional.
- No dispone de geometría GPS validada pista a pista, DEM integrado ni calibración independiente de campo.
- No ha demostrado precisión, superioridad ni mejora de decisiones frente a sistemas existentes.

## 5. Trazabilidad y límites de la evidencia
Cada snapshot meteorológico utiliza un SHA-256 canónico y cada captura tiene un capture_id distinto. La interfaz separa la hora de captura de la hora de referencia del pronóstico.

**Límite:** trazabilidad de una previsión no equivale a validación científica de esa previsión. Los cuantiles P10–P90 no son intervalos calibrados.

## 6. Estado real de datos y producción — 13 diciembre 2026
- GET /api/health en producción: HTTP 200; persistence.state=ready; PostGIS 3.7.0; ocho tablas requeridas por readiness presentes.
- El mismo resultado declara persistence.auto_init=true. No existe una variable PERSISTENCE_AUTO_INIT configurada en el servicio; se aplica el valor por defecto del código.
- Los logs de Railway registran inicialización automática durante peticiones de producción. No fue una migración versionada ejecutada mediante el workflow production-migrate.
- Se observaron respuestas HTTP 503 en peticiones de predicción, seguidas de respuestas 200; la causa de los errores ValueError sigue sin determinarse.
- No hay evidencia de DEM, Sentinel-1/2, observaciones independientes pista a pista ni backtest científico externo.

**Interpretación:** ready describe la disponibilidad técnica del esquema en el momento de la consulta. No acredita la validez de los datos ni del modelo.

## 7. Piloto propuesto: 4–8 semanas en modo sombra
1. Preparar fuentes, licencias, geometrías, observaciones y protocolo.
2. Ingerir y controlar calidad sin intervenir en decisiones de explotación.
3. Comparar escenarios con observaciones independientes fechadas.
4. Evaluar completitud, emparejamiento temporal, sesgo, error absoluto cuando la variable sea comparable y frecuencia de estados no disponibles.

Los umbrales se acuerdan antes del análisis. No se promete una cifra de precisión.

## 8. Decisión solicitada
Acordar un piloto de evaluación en modo sombra, acceso autorizado a datos, responsables técnicos y criterios de aceptación medibles.

**Condición de uso:** salidas experimentales de cribado. No aptas para decisiones de seguridad, apertura/cierre ni explotación de remontes o pistas.
