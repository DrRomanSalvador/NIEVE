# NIEVE — MVP de plataforma predictiva de nieve

**Producto:** plataforma predictiva de evolución del manto nivoso y apoyo a decisiones de explotación de montaña.  
**Estado:** plataforma/prototipo preoperacional desplegado; predictor de nieve no validado. NieveOps está desplegado por separado. El motor físico-estadístico multicapa completo y su validación independiente siguen pendientes.  
**Ámbito objetivo:** Formigal y Panticosa; granularidad por cota/sector y por tramo de pista solo con geometría oficial y validación espacial suficiente.

## Propuesta de valor
NIEVE unifica cinco capas: observaciones meteorológicas/nivológicas, previsión multimodelo y ensembles, teledetección satelital, topografía oficial y modelo físico-estadístico del manto. Preserva procedencia, escala, frescura, incertidumbre y estado de validación. El objetivo es anticipar la evolución de SWE, espesor, densidad y cobertura, con escenarios y abstención cuando los datos no sostienen una estimación.

La oferta comercial es la **implantación y puesta en servicio de un MVP predictivo**, con entregables de integración, modelización, calibración, backtest y despliegue. No se limita a consulta de datos en modo sombra. Cada capacidad pasa sus gates técnicos y científicos antes de habilitarse para uso operativo.

## Capacidades y evidencia disponible

| Componente | Evidencia actual | Estado |
|---|---|---|
| Herramientas P0 | Escenarios editables, registro de decisión local y exportación JSON/CSV | Integrado; sin libro multiusuario servidor |
| ECMWF IFS/AIFS/ENS | Probe CI descargó 9 GRIB2 de tres ciclos: 2026-12-14 18Z, 2026-12-15 00Z y 06Z, separados 6 h | Los mismos tres ciclos ya estaban en PR #93; no son ciclos adicionales. Descarga técnica verificada, habilidad local no demostrada |
| Sentinel-2 L2A COG | Tres escenas reales de un tile, dos con nubosidad alta | Cadena de adquisición/lectura probada; licencia/metadata y validación pendientes |
| CNIG MDT05 | Consulta WCS y derivados de elevación, pendiente y orientación | Integrado; terreno desnudo, no geometría oficial de pistas |
| ERHIN 2013/14 | 44 registros, 22 sitios, 2 fechas; 38 MEASURED y 6 UNREAD | Dataset histórico real; el join GIS oficial sigue `ROBOTS_UNVERIFIED`, 0 puntos elegibles |
| ERHIN publicado 2008–2013 | Acumulación anual de nieve publicada para 10 telenivómetros y 6 años | Baselines temporales/espaciales OOS reproducidos; no hay forecasts ECMWF emparejados ni validación del manto |
| SAIH Ebro N003/N004 | Resúmenes históricos indexados; Bachimaña 2025 media 98 cm/máx. 187 cm y SWE media 173,56 mm/máx. 614,80 mm | Coordenadas ETRS89/UTM30 contrastadas con publicación; raw time series no ingested; live host timeout en CI |
| MITECO ASTER/VAFN | Modelo distribuido y reportes semanales de SWE/VAFN; CHE 14/12/2026 publica Gállego-Búbal 22,5 hm³ y Gállego-Sabiñánigo 5,1 hm³ | Referencia/modelo regional, no ground truth ni medición en pista |
| Copernicus CLMS | SWE V1/V2 5 km, FSC 20 m, GFSC/WDS/SWS/SAR Wet Snow 60 m | Productos identificados; ingesta ráster pendiente |
| Aramón | Estado operativo individual de pistas y espesor agregado por sector | Etiquetas operativas; no espesor medido por pista |
| Panticosa pilot UI | 46 pistas del catálogo público; selector de estación, ventana Sentinel-2 independiente y referencia N004 Bachimaña | Selección y cobertura de búsqueda separadas; OSM/GIS no certificado y sin geometría oficial de pistas |
| Calibradores estadísticos | Métricas, PAVA isotónica y corrección residual estratificada | Código integrado; fixtures, no ajuste empírico |
| Motor nivológico | Baseline experimental de una capa, no calibrado | Sustitución por motor multicapa pendiente (issue #109) |

## Entregables de implantación

1. **Datos y licencias:** conectores reproducibles para AEMET, SAIH, ERHIN/MITECO, CLMS, ECMWF y CNIG; inventario de cobertura, frescura, QC, términos y atribución.
2. **Topografía y unidad espacial:** DEM y geometrías oficiales autorizadas; segmentación por cota, pendiente, orientación y exposición, con trazabilidad de resolución.
3. **Motor físico multicapa:** balances conservativos de masa y energía, estados de hielo/agua líquida, metamorfismo, compactación, fusión, percolación y redistribución cuando sea identificable.
4. **Asimilación y calibración:** operadores y errores por tipo de observación; ajuste de parámetros físicos solo en train; calibración residual y probabilística versionada.
5. **Backtest temporal y espacial:** temporadas y estaciones holdout, nested CV, benchmarks, ablaciones y métricas por variable, cota, orientación, horizonte y temporada.
6. **Producto y despliegue:** panel/API con previsión, observación, estimación, incertidumbre, cobertura, procedencia, frescura, abstención, registro de decisiones y monitorización.

## Validación y aceptación

La matriz de gates vigente y el detalle de evidencia se mantienen en [docs/agent/SCIENTIFIC_GATE_STATUS_2026-12-15.md](agent/SCIENTIFIC_GATE_STATUS_2026-12-15.md). A 15-12-2026: DATA_READY, PRECALIBRATION_BACKTESTED, CALIBRATED, SEALED_OOS_EVALUATED y VALIDATED_FOR_SCOPE = NO. Panticosa = NOT EVALUABLE como holdout predictivo. La mera existencia de sensores AEMET o de enlaces GIS MITECO no acredita series descargadas.
No se declara predictor validado hasta disponer de observaciones independientes de espesor/SWE con coordenadas, fecha, unidad, instrumento y QC; split temporal por temporada y espacial por estación/sector congelados; comparación con persistencia, climatología, ERA5-Land, ASTER/VAFN y NWP sin calibrar; métricas MAE, RMSE, bias, CRPS, Brier/BSS, fiabilidad, cobertura de intervalos y skill; y artefactos reproducibles con hashes.

## Límites actuales
- Railway production ejecuta `DATA_MODE=public` en el SHA `30a6d1adda250a0b6d06b5bc1db8a2780f8f08c4` (deployment `6535a73a-45a8-4815-a4c6-08111e6c820a`, `SUCCESS`), con `INGESTION_SCHEDULER_ENABLED=true`, `PERSISTENCE_AUTO_INIT=false`, readiness lista y persistencia continua en PostgreSQL. PR #137 está desplegada en SHA `e63bca2` y elimina el DDL implícito de `continuous_store._ensure_schema()`; la auditoría de `backend/app` deja únicamente la inicialización de `db.py` protegida por `PERSISTENCE_AUTO_INIT=true` y el runner explícito `migrate.py`. (W42, CI del SHA exacto). PR #138 está fusionada y desplegada; `GET /api/v1/sources/public` expone `OPEN_METEO_FREE_FORECAST_API` y `NONCOMMERCIAL_ONLY` (verificador Railway VERIFIED). La integración pública de Open-Meteo está activa técnicamente, pero el endpoint gratuito alojado solo permite uso no comercial. `commercial_forecast_configured=false`: no existe licencia/clave comercial configurada. Además, `ECMWF_OPEN_DATA_ENABLED=true` no equivale a una fuente operativa persistida: el estado observado es `DEGRADED` por `NWP_SCHEMA_MISSING`; la descarga de GRIB funciona, pero la escritura de forecasts está bloqueada por la ausencia de las tablas NWP en PostgreSQL. Los datos ECMWF Open Data constan con licencia CC BY 4.0 y uso comercial permitido con atribución; sin embargo, el adaptador actual no alimenta el motor de predicción, por lo que todavía no reemplaza el forecast basado en Open-Meteo. La migración está pendiente de backup y restore verificados. Por tanto, este modo público sirve para evaluación técnica no comercial; no puede usarse en un piloto comercial, actividad promocional o servicio empresarial hasta contratar el plan comercial y usar `customer-api.open-meteo.com`, o sustituirlo por una fuente con derechos comerciales acreditados.
- El motor actual es experimental y no calibrado; la arquitectura multicapa está diseñada, no implementada.
- No hay espesor medido en cada pista. Acceso público no implica derecho comercial; cada proveedor y producto requiere revisión de licencia y atribución antes de activación comercial. no se declara precisión científica sin backtest independiente; no se toman decisiones operativas de apertura ni seguridad. SAIH/ERHIN son puntos/campañas; Aramón publica estado por pista y espesor agregado por sector.
- No hay backtest OOS ni calibración empírica independiente completados.
- No se ofrece decisión automática de apertura/cierre, seguridad, estabilidad ni peligro de aludes.
- Los cuantiles del ensemble no son intervalos calibrados hasta superar validación.

## Condiciones comerciales

**Bloqueo de licencia meteorológica:** el modo público desplegado usa el endpoint gratuito de Open-Meteo, restringido a uso no comercial. La licencia CC BY 4.0 de los datos no concede por sí misma permiso para usar comercialmente el servicio API gratuito. No ofrecer forecast meteorológico basado en ese endpoint para Aramón ni usarlo en material promocional; primero debe existir suscripción comercial y endpoint/clave de cliente, o una fuente alternativa cuya licencia comercial esté verificada.

Contrato de implantación del MVP predictivo, con alcance, hitos y aceptación definidos en propuesta específica. Precio, calendario, impuestos, responsabilidades, SLA, tratamiento de datos, propiedad intelectual y soporte requieren aprobación y revisión jurídica; no existe tarifa aprobada en el repositorio. Derechos revisados por producto/proveedor.

## Línea de producto NieveOps

**Release:** PR #114 fusionada en `aea74a44f9477cecf1332110381b774ca6f44d93`; Railway deployment `e5b27b73-9f66-4981-80d7-57e300b521f6` SUCCESS y servicio online según lectura del entorno 15-12-2026. Esto acredita despliegue técnico, no aceptación científica.

Se añade una línea de planificación operativa de demanda y recursos, diferenciada del motor nivológico. La rama de desarrollo incorpora un baseline histórico de mismo día de semana, cálculo de dotación/coste con estándares aportados por el cliente, prevalidación CSV sin persistencia, perfil de calidad de históricos y backtest cronológico expanding-window sin fuga temporal. La planificación excluye registros de la misma fecha o posteriores; el backtest está limitado a 5.000 filas por ejecución. No existe todavía forecast entrenado de afluencia, integración de datos privados Aramón, optimizador matemático de turnos ni optimizador de producción de nieve. La oferta piloto debe condicionarse a datos autorizados, validación temporal fuera de muestra, revisión de restricciones laborales y aprobación humana. No se afirma ahorro ni rendimiento específico de Aramón sin evaluación con sus datos.
