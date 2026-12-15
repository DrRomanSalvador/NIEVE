# NivoFusion-Pyrenees 0.6.1 — ficha de producto y estado de validación\n\n> **Actualización de release 15-12-2026:** main `aea74a44f9477cecf1332110381b774ca6f44d93`; PR #114 fusionada; Railway deployment `e5b27b73-9f66-4981-80d7-57e300b521f6` SUCCESS y servicio NIEVE online. PR #114 incorpora NieveOps de planificación semanal basada en histórico/escenarios, validación CSV, perfil de calidad y backtest baseline. Esto no modifica el estado del predictor nivológico: sigue experimental, de una capa, sin calibración empírica ni validación OOS. Los gates científicos vigentes se detallan en [SCIENTIFIC_GATE_STATUS](agent/SCIENTIFIC_GATE_STATUS_2026-12-15.md).

## Descripción

NivoFusion-Pyrenees es un prototipo de análisis meteorológico y simulación nivológica simplificada para Formigal y Panticosa. Combina una previsión meteorológica horaria de 336 pasos, un catálogo sectorial de 147 entradas, un ensemble Monte Carlo y una interfaz/API para explorar indicadores modelados de continuidad física y escenarios de lluvia sobre nieve (ROS).

**Estado comercial correcto:** prototipo técnico desplegado, apto para demostración y evaluación controlada. No es un sistema de explotación de estación ni un producto de decisión operativa validado.

## Problema que puede ayudar a explorar

En un piloto con una estación, el sistema puede servir como interfaz común para:
- revisar el forzamiento meteorológico previsto en varios horizontes;
- identificar sectores/pistas que el modelo señala para revisión adicional;
- comparar escenarios simulados bajo los mismos contratos de entrada;
- conservar la procedencia de los snapshots meteorológicos y distinguir la hora de captura de la hora de referencia del pronóstico.

Estas son capacidades de software y casos de uso propuestos. No se ha medido que mejoren decisiones, tiempos operativos, costes, seguridad ni resultados comerciales.

## Capacidades implementadas en 0.6.1

- API FastAPI y visor web para Formigal y Panticosa.
- Catálogo de 147 entradas agrupadas por seis sectores.
- Previsión Open-Meteo consultada en una coordenada representativa por estación; modo demo sintético separado.
- Ensemble Monte Carlo y horizontes 24 h, 48 h, 72 h, 7 días y 14 días.
- Indicadores modelados de continuidad física y cribado ROS.
- Registro explícito de procedencia meteorológica y de observaciones sectoriales.
- Persistencia PostgreSQL implementada para snapshots meteorológicos, filas horarias y eventos de captura; el snapshot exige 336 filas ordenadas y seis campos numéricos finitos.
- Identidad canónica SHA-256 del contenido meteorológico, separada de los metadatos de captura.
- Caché de ciclo meteorológico en proceso: TTL 60 s, máximo 256 entradas. La caché de resultados de simulación también es local al proceso: TTL 300 s, máximo 256 entradas; los mapas de locks asociados también son locales.
- Visor con scrubber discreto, reproducción de horizontes, actualización configurable y presentación separada de timestamps de captura y pronóstico.

## Qué significan los resultados

Las probabilidades y cuantiles que muestra la aplicación son **salidas del modelo**, no frecuencias observadas ni probabilidades empíricas calibradas. La continuidad física es un indicador heurístico calculado por el ensemble; no equivale a apertura de pista.

La aplicación no dispone actualmente de geometría GPS verificada por pista, perfiles longitudinales contrastados, DEM validado integrado, procesamiento operativo de píxeles/máscaras Sentinel-1/2 ni una serie de observaciones de campo pista a pista. La coordenada meteorológica representativa no constituye una malla meteorológica por pista.

El adaptador de Aramón puede aceptar rangos de espesor sectoriales cuando el parte tiene fecha, frescura y atribución inequívoca. Ese rango no es una medición de cada pista y su conversión a SWE depende de una densidad asumida. Si el parte no es utilizable, el estado inicial se mantiene sintético y se etiqueta como tal.

## Datos y límites

| Componente | Estado comprobado en el código |
|---|---|
| Meteorología | Previsión externa Open-Meteo en una coordenada representativa por estación; no observación local |
| Horizonte | 336 pasos horarios requeridos |
| Catálogo | 147 entradas; metadatos sectoriales, no trazados GIS |
| Geometría por pista | No disponible/verificada |
| DEM y corrección orográfica por pista | No integrados |
| Sentinel-1/2 | No hay pipeline de lectura de píxeles/máscaras |
| Nieve de campo | Sin series independientes pista a pista de espesor, densidad, agua líquida o porosidad calibrada |
| Operación de estación | Sin feed oficial de apertura, remontes, trabajos o incidencias |
| Calibración | Sin backtesting temporal, validación fuera de muestra ni calibración probabilística |

No deben interpretarse las alertas como avisos oficiales, ni los colores como estado de apertura. El sistema no modela estabilidad del manto, peligro de aludes, rescate ni seguridad de explotación.

## Persistencia y estado de validación

La capa de persistencia implementa una transacción para el snapshot, sus 336 filas horarias y el evento de captura. **[VERIFICADO en CI #264, SHA f66a95e379b400186a47c833042d89bd50c7364d]** Se ejecutaron seis pruebas contra un servicio PostgreSQL 16 aislado: inserción de 336 filas; fallo inducido en la fila 168 con rollback completo y cero filas huérfanas; concurrencia con dos conexiones independientes; idempotencia de las filas horarias con dos eventos de captura; bloqueo HTTP 503 antes de simulación; y endpoint /health. Resultado: 6 passed, 130 deselected, 1 warning. La prueba de rollback registra el error inducido como parte esperada del test. **Límite:** el job crea las tres tablas de snapshot con las columnas y restricciones relevantes; no aplica el esquema PostGIS completo database/init.sql ni prueba las tablas de predicciones/observaciones.

El despliegue actual tiene una réplica de la API. Tanto la caché meteorológica (`cycle_id`, TTL 60 s) como la caché de resultados de simulación (TTL 300 s) y sus locks son locales al proceso. Con varias réplicas, cada proceso mantendría entradas y exclusiones independientes: será necesario coordinar entre procesos la adquisición de un lease/single-flight, la publicación del resultado, la expiración y la recuperación ante fallos. Redis u otro almacén compartido podría proporcionar esas primitivas; su elección e implementación no están realizadas ni validadas. Una caché compartida sin protocolo de coordinación no garantiza exclusión mutua ni idempotencia.

## Pruebas existentes y pendientes

**Comprobado por CI #264 en el SHA f66a95e379b400186a47c833042d89bd50c7364d:** suite general 132 passed, 4 skipped, 1 warning en 3.18 s; PostgreSQL 16 aislado 6 passed, 130 deselected, 1 warning en 2.13 s; navegador Playwright 1 passed en 9.0 s; JavaScript, Docker Compose y build de imagen API correctos. Artefacto de navegador: nieve-browser-e2e (ID 16687830472), con capturas y reporte. La prueba de digest canónico permanece en la suite general.

**Pendiente de evidencia independiente:**
1. Aplicar database/init.sql en PostgreSQL/PostGIS aislado y ampliar la integración a la inicialización completa, tablas de predicciones y observaciones.
2. Añadir pruebas de navegador para timestamps, procedencia, HTTP 503 y estados sin geometría.
3. Incorporar geometrías GPS y DEM con procedencia/licencia y validación topográfica.
4. Incorporar observaciones de campo sincronizadas e independientes.
5. Realizar backtesting temporal y validación fuera de muestra; evaluar Brier score, CRPS, calibración y discriminación antes de presentar probabilidades como predictivas.
6. Comparar resultados con referencias operativas y meteorológicas bajo un protocolo acordado con la estación.

## Propuesta de piloto

Un piloto inicial debe limitarse a evaluación retrospectiva y modo sombra, sin conexión a decisiones de apertura/cierre. La estación aportaría datos con licencia y trazabilidad (geometrías, observaciones de nieve, meteorología local y registros operativos históricos). Se definirían previamente variables objetivo, ventanas temporales, reglas de exclusión y métricas. La aceptación del piloto dependería de resultados fuera de muestra y de una auditoría de datos independiente.

**No se dispone todavía de evidencia para afirmar superioridad frente a modelos meteorológicos, herramientas nivológicas o sistemas operativos existentes.**

## Estado de entrega

- Código: `DrRomanSalvador/NIEVE`, rama `main`, versión `0.6.1`.
- Cierre de código de referencia: `a663370a530ac053b4e3841eef64faffa18b59a8`.
- PRs integradas: #6, #7, #8 y #9.
- Despliegue Railway: servicio API en una réplica; PostgreSQL separado y online.
- Estado global: MVP técnico desplegado; transacción de snapshots validada en PostgreSQL 16 aislado a nivel de tablas meteorológicas; validación PostGIS integral, científica y geoespacial pendiente.


## Estado del endpoint Railway — comprobación posterior
**[VERIFICADO por CI #277, smoke read-only]** El endpoint público /api/health responde HTTP 200 y devuelve modelo 0.6.1, 147 pistas, persistence.state=degraded, mode=waiting_for_postgis, schema_ready=false y last_checked_at=null. En db.py, waiting_for_postgis es también el estado inicial antes de intentar inicializar la conexión. Por tanto, esta respuesta no demuestra que falte PostGIS ni que la persistencia esté rota.

**[AUSENTE / NO VERIFICADO]** No se ha comprobado si la conexión de Railway puede inicializar PostGIS. Una petición de predicción podría insertar una captura real; no se ha usado como prueba en producción. Los logs recientes consultados no contienen eventos persistence_ready ni persistence_waiting. El Compose local con postgis/postgis sí completó el E2E, aunque la primera consulta de salud también muestra el estado previo a inicialización.
