# NIEVE — NivoFusion Pyrenees

**Prototipo experimental de ingestión y análisis meteorológico/nivológico para Formigal y Panticosa.** Este repositorio contiene componentes en desarrollo; la existencia de un adaptador o una fuente identificada no demuestra que esté activa, licenciada para uso comercial, integrada en producción o validada científicamente. Las salidas modeladas no son observaciones ni decisiones operativas.

> **Estado de release (24-12-2026, corte de datos 22:01:51 UTC): NO VALIDADO CIENTÍFICAMENTE · NO LIBERADO COMERCIALMENTE · NO APTO PARA DECISIONES OPERATIVAS O DE SEGURIDAD.** El estado detallado, las fuentes realmente integradas, las limitaciones, las tareas pendientes y las condiciones de validación están en [el guion ejecutable de validación científica](docs/SCIENCE_EXECUTION_PLAN.md) y en [su plan legible por máquina](data/SCIENCE_VALIDATION_PLAN.json). En Neon se verifican 6 ejecuciones NWP y 1.116 valores; 15 snapshots de fuentes; 0 observaciones normalizadas, 0 snapshots meteorológicos normalizados, 0 predicciones por pista, 0 observaciones ERHIN y 0 diagnósticos estratosféricos persistidos. MET Norway está persistido en ambos centros (91 pasos por centro); AEMET montaña devolvió 5 días; CHE ERHIN aportó un resumen semanal de cuenca; el parte Aramón devolvió 4 observaciones sectoriales, con derechos de reutilización pendientes. AEMET estación/histórico no dispone de clave en Render; SAIH encontró 2 estaciones pero 0 lecturas; la URL española CAAML de Aragón devolvió HTTP 404; PR #314 añade fallback a siete idiomas oficiales, pendiente de despliegue. El adaptador NOAA GFS 10 hPa ya alcanza la decodificación con el producto primario `gfs_0p25`, pero ecCodes falla por un contrato de retorno incorrecto (`not enough values to unpack`, 24-12-2026 22:24:48Z); PR #317 cambia a `codes_get_array` y acota la banda global 60N. Sigue sin persistir ejecuciones ni valores hasta desplegar y verificar el arreglo. NOAA CPC AO/NAO/PNA sí está ONLINE y persistido: 28.114/28.113/28.113 registros diarios hasta 2026-12-22, aunque aún sin tabla normalizada ni skill validado. PR #302 está fusionada y la adquisición/persistencia real en Neon está verificada (AO/NAO/PNA: 28.114/28.113/28.113 filas; SHA-256 por serie). PR #316 añade refresco exitoso cada 24 h y bloqueo de petición de 15 min, pendiente de merge/despliegue. Los índices son covariables troposféricas, no diagnóstico SSW. PR #312 retiró el polling automático de Open-Meteo gratuito tras HTTP 429; los snapshots históricos se conservan, pero no se presentan como actuales. El último backtest independiente versionado sigue siendo NO_EVALUABLE (0 pares forecast-observación compatibles). El gate ejecutable impide declarar un objetivo validado sin datos independientes, hindcast temporal, holdout sellado, comparación con baseline, calibración, IC del 95 % positivo, hashes y revisión independiente.

> **Fotografía histórica de producción (17-12-2026; NO ES ESTADO ACTUAL):** Railway ejecuta `DATA_MODE=public` en el SHA `30a6d1adda250a0b6d06b5bc1db8a2780f8f08c4` (deployment `6535a73a-45a8-4815-a4c6-08111e6c820a`, `SUCCESS`); `GET /ready` está listo, `PERSISTENCE_AUTO_INIT=false`; PR #137 está desplegada en SHA `e63bca2` y elimina el DDL implícito de `continuous_store._ensure_schema()`. La auditoría de los 43 módulos `backend/app` deja solo la inicialización de `db.py` protegida por `PERSISTENCE_AUTO_INIT=true` y el runner explícito `migrate.py`. `INGESTION_SCHEDULER_ENABLED=true`, `ENABLE_GEOPROCESSING_API=false` y `commercial_forecast_configured=false` (verificación W42 de CI sobre el SHA exacto). Las capturas meteorológicas públicas se persisten en PostgreSQL. Las descargas ECMWF Open Data están habilitadas, pero la persistencia está `DEGRADED`: producción devuelve `NWP_SCHEMA_MISSING` porque faltan las tablas `nwp_forecast_run` y `nwp_forecast_value`. Por tanto, los GRIB descargados no se contabilizan como forecasts ECMWF persistidos. Aunque los datos ECMWF Open Data constan como CC BY 4.0 con atribución y permiten uso comercial, el adaptador actual no alimenta el motor de predicción; por ello no sustituye todavía a Open-Meteo en el forecast servido. La migración `database/migrations/20261215_001_nwp_forecasts.sql` sigue pendiente; no se aplica hasta disponer de backup privado y restore de prueba. El endpoint gratuito alojado de Open-Meteo es **solo para uso no comercial**; el modo público actual no acredita licencia comercial. Para demostraciones promocionales, pilotos o actividad empresarial se requiere una suscripción comercial de Open-Meteo y `customer-api.open-meteo.com`, o una fuente alternativa con derechos comerciales. AEMET/SAIH no tienen feed/credenciales configurados; el parte de Aramón estaba degradado por antigüedad; CHE ERHIN no estaba disponible en la última revisión. El motor físico-estadístico sigue siendo experimental, sin backtest independiente suficiente de forecast/espesor/SWE; `UNCALIBRATED_LOCAL` no se debe retirar. El catálogo de fuentes que consume el backend se carga desde `data/SOURCES_REGISTRY.json`. PR #138 está fusionada y desplegada: el catálogo runtime `GET /api/v1/sources/public` expone `OPEN_METEO_FREE_FORECAST_API` con restricción `NONCOMMERCIAL_ONLY`; Railway verifier `533b67b9-6f3e-40b7-bb55-783012747fde` quedó VERIFIED en el deployment `6535a73a-45a8-4815-a4c6-08111e6c820a`. El SHA desplegado se consulta en `/api/health`; el estado de las fuentes en `/api/ingestion/status` y `/api/ingestion/continuous-store`. En el deployment `6535a73a-45a8-4815-a4b6-08111e6c820a`, los verificadores Railway confirmaron: health público, predicción Formigal vía `open_meteo_public`, persistencia `postgresql` y protección 401/403 del endpoint de refresh.

## MVP estático gratuito de apoyo a decisiones (experimental)

El subdirectorio [mvp/](mvp/README.md) contiene un dashboard estático separado del motor nivológico principal. Integra previsión global MET Norway para Formigal y Panticosa, geometrías comunitarias OSM y elevación SRTM; la actualización meteorológica sigue el ciclo global de seis horas, no es tiempo real. No contiene observaciones de pista, estado oficial de apertura, riesgo de aludes ni umbrales operativos validados. Las alertas y ventanas de innivación son señales de cribado con umbrales no aprobados por el operador. No acredita fiabilidad superior al mercado ni una valoración comercial superior a 10.000 €.

El refresco en directo requiere aceptación humana previa de los términos MET Norway y configuración explícita de `METNO_TERMS_ACCEPTED=true`; la publicación estática requiere conectar el servicio gratuito descrito en `render.yaml`. Límites, licencias y despliegue: [mvp/README.md](mvp/README.md).

## Producto

NIEVE está diseñado para producir por ámbito espacial y horizonte: cobertura nival observada/estimada; evolución estimada de SWE, espesor y densidad cuando exista soporte de observación y estado identificable; forzantes meteorológicos multimodelo; cambios esperados del manto; incertidumbre; procedencia y suficiencia de evidencia; y explicación de factores con abstención cuando los datos no permitan una estimación defendible.

Una salida a escala de píxel, celda o tramo no es una medición directa en ese lugar. La resolución efectiva no puede ser más fina que el soporte conjunto de observaciones, modelo y topografía.

## Arquitectura objetivo de cinco capas

La arquitectura siguiente describe el diseño objetivo; no implica que todas las capas estén integradas, activas, licenciadas o validadas en el release actual.

1. **Observaciones meteorológicas y nivológicas.** Estaciones AEMET/Meteocat, redes hidrológicas y campañas de campo. Conservar magnitud, unidad, estación, coordenadas, cota, instrumento, tiempos de observación/recepción, QC, incertidumbre, licencia y soporte espacial.
2. **Previsión meteorológica multimodelo y ensembles.** ECMWF IFS/AIFS/ENS y otros modelos admitidos por cobertura/licencia. Conservar proveedor, modelo, ciclo, miembro, resolución, lead time, variable y unidad. No contar miembros/modelos correlacionados como muestras independientes.
3. **Observación satelital.** Sentinel-2 L2A, Sentinel-1 y productos Copernicus CLMS de fracción de nieve y estado superficial. Conservar adquisición, resolución, CRS, QA, nubosidad, sombras, geometría, versión y checksum. FSC/NDSI/SCL/SAR wet-snow describen cobertura/clasificación; no miden directamente espesor o SWE.
4. **Topografía oficial.** CNIG MDT05, LiDAR y cartografía oficial tras descarga y QA. Derivar elevación, pendiente, orientación y exposición con CRS, datum, época, resolución y NoData explícitos. GIS comunitario no es geometría oficial de estación.
5. **Modelo físico-estadístico del manto.** Balance de masa y energía, evolución de capas, asimilación de observaciones, corrección estadística residual e incertidumbre. Calibración y evaluación temporal/espacial independientes.

## Inventario de fuentes identificadas

La tabla es un inventario de investigación y disponibilidad potencial. No debe interpretarse como una lista de integraciones operativas: cada fuente requiere verificación independiente de acceso, actualización, cobertura, licencia, persistencia y calidad.

| Fuente | Variable útil | Resolución/soporte y límite |
|---|---|---|
| AEMET OpenData — Formigal-Sarrios | Observaciones de estación, incluida nieve cuando el parte/campo la informa | Punto de estación; no representa todas las pistas. Histórico sujeto a endpoint, clave y términos. |
| MITECO/CHE ERHIN | 113 pértigas y 11 telenivómetros en Pirineos (inventario MITECO publicado; métrica: recuento de red; intervalo: inventario oficial consultado el 15-12-2026; fuente: MITECO ERHIN). Dataset 2013/14 en el repo: 44 registros, 22 sitios, 2 fechas, 38 MEASURED y 6 UNREAD (periodo: campañas 2013/14; métrica: recuento y estado de registros; intervalo: dataset local completo; fuente: data/erhin_field_campaign_2013_2014.json). | Puntos de campo; la tabla no contiene coordenadas. Dos campañas no constituyen una serie continua ni medición por pista. |
| ERHIN histórico adquirido (17-12-2026) | 170 ZIP de informes semanales con 1091 PDF (2019-11-19 a 2026-05-12, 7 grupos de cuenca), 15 documentos ASTER/VAFN, 12 de teledetección y 6 de glaciares, todos con SHA-256 (periodo: 2019-2026 por nombre de fichero; métrica: documentos descargados; intervalo: ejecución 17-12-2026; fuente: data/erhin_historical_acquisition_manifest.json). | Archivo documental con salidas modeladas ASTER; no son observaciones ni series extraídas. Descargas SHP/GML de gis.miteco.gob.es bloqueadas (robots.txt no verificable). Detalle: docs/ERHIN_HISTORICAL_ACQUISITION.md. |
| MITECO ASTER / VAFN | Evolución diaria modelada de SWE y caudales de fusión | Modelo hidrológico distribuido por celdas según pendiente, orientación y vegetación; referencia regional, no ground truth. |
| MITECO informes nivales | VAFN estimado, cobertura, cota de inicio y superficie innivada por cota | Informes semanales noviembre–mayo; desde 2021–22 incluyen teledetección; escala cuenca/subcuenca. |
| Copernicus CLMS Fractional Snow Cover | Fracción de cobertura Sentinel-2 | 20 m desde 2016; nubes/sombras producen faltantes. |
| Copernicus CLMS GFSC / Wet-Dry Snow / SAR Wet Snow | Cobertura y estado superficial | Productos de 60 m; frecuencia condicionada por adquisición. No mide espesor local. |
| Copernicus CLMS SWE V2 | SWE diario y banda de varianza | Northern Hemisphere, 5 km, 2024–presente; retrieval satelital/modelado regional, no medición por pista. |
| Copernicus CLMS SWE V1 | SWE diario | Northern Hemisphere, 5 km, 2006–2024; versión histórica que debe mantenerse separada de V2. |
| Sentinel-2 L2A COG | Reflectancia B03/B11 y SCL para cribado | Tres escenas reales procesadas en un tile; no validación espacial independiente. Discrepancia de licencia/metadata STAC por resolver. |
| ERA5-Land | Profundidad de nieve horaria modelada | Periodo: 1950–presente; métrica: snow_depth en m; intervalo: horario, rejilla 0,1° (~9–11 km); fuente: Open-Meteo/Copernicus. El API no expone snowfall ni precipitación en este modelo. |
| CERRA | Snowfall, precipitación, temperatura y viento de reanálisis regional | Periodo: 1985–junio 2021; métrica: snowfall_sum, precipitation_sum, temperature_2m_mean y wind_speed_10m_mean; intervalo: diario, rejilla 5 km; fuente: Open-Meteo/Copernicus. Reanálisis, no previsión operativa ni observación puntual. |
| ECMWF Open Data IFS/AIFS/ENS | Predicción meteorológica y ensemble | Periodo: 14–15/12/2026; métrica: 3 ciclos/9 GRIB2; intervalo: 18Z, 00Z y 06Z; fuente: probes PR #93/#114. Son los mismos tres ciclos en ambos probes; no cumplen el requisito de dos ciclos adicionales. Descarga técnica no equivale a skill local. |
| ERHIN publicado 2008–2013 | Acumulación anual de nieve derivada de observaciones de telenivómetro | Periodo: 2008–2013; métrica: MAE/RMSE/bias del baseline climatológico temporal; intervalo: test rolling-origin 2012–2013, n=20; fuente: Navarro-Serrano & López-Moreno (2017), DOI 10.18172/cig.3042. MAE 185,083 cm; no es habilidad ECMWF ni profundidad del manto. |
| Geosciences / upper Gállego | Coordenadas ETRS89 de sensores CHE-SAIH y estaciones AEMET; curvas diarias publicadas de espesor en refugios | Periodo: 2015–2022; métrica: ubicación de sensores y series representadas en figura; intervalo: publicación diaria/gráfica, no fichero bruto AEMET; fuente: Cancer-Pomar et al. (2023), DOI 10.3390/geosciences13020040, CC BY 4.0. |
| SAIH Ebro N003/N004 | Altura de nieve (cm), SWE (mm), temperatura y presión | Periodo: año 2025 y mayo de 2026; métrica: espesor medio/máximo y SWE medio/máximo por estación; intervalo: agregados anual y mensual, no serie bruta; fuente: fichas oficiales SAIH N003/N004 y `data/saih_telenivometer_historical_summaries_2025_2026.json`. Bachimaña (Panticosa, 2220 m): 2025, media 98 cm/máx. 187 cm y SWE media 173,56 mm/máx. 614,80 mm; mayo 2026, media 54 cm/máx. 79 cm. Canal Roya (1971 m): 2025, media 55 cm; máximo 364 cm fechado el 29/07/2025, marcado anomalía QC y excluido. Acceso live falló en CI el 15/12/2026. UTM zona 30; datum contrastado como ETRS89 / EPSG:25830 con Cancer-Pomar et al. (2023). |
| CHE ERHIN semanal | Reserva nival ASTER y variación prevista a 7 días por cuenca | Periodo: parte 14/12/2026; métrica: reserva nival modelada; intervalo: agregados por punto de control, no por pista; fuente: CHE ERHIN. Gállego-Búbal 22,5 hm³ y Gállego-Sabiñánigo 5,1 hm³; modelo hidrológico regional, no observación independiente ni medición en Panticosa/pistas. |
| CNIG MDT05 | Elevación, pendiente y orientación | DEM de terreno desnudo; asociación GIS oficial de pistas y cobertura efectiva pendientes. |
| Panticosa pilot UI | Catálogo de 46 pistas, selección independiente y búsqueda Sentinel-2 por ventana propia; históricos N004 Bachimaña | Periodo: catálogo público consultado en P1; métrica: 46 nombres/dificultades; intervalo: inventario sin GPS; fuente: parte público Aramón. Cotas internas no verificadas y geometría oficial de pistas ausente. |\n| Aramón parte oficial | Estado operativo individual de pistas y espesor comunicado por sector | Etiquetas open/closed por pista; el espesor es agregado/sectorial, no medición de profundidad individual por pista. |

La evidencia por fuente/producto se registra en docs/agent/ y [issue #78](https://github.com/DrRomanSalvador/NIEVE/issues/78). Acceso público, licencia de datos, términos API y redistribución son controles separados.

## Calibración física-estadística

La especificación reproducible está en [docs/PREDICTIVE_MODEL_CALIBRATION.md](docs/PREDICTIVE_MODEL_CALIBRATION.md). Define modelo de estado multicapa, balance de masa/energía, forzantes, asimilación, calibración de parámetros físicos, corrección residual por cota/orientación/pendiente/horizonte, calibración probabilística, intervalos, hindcast bloqueado y métricas. Los calibradores de PR #95 son herramientas metodológicas probadas con fixtures; no equivalen a parámetros ajustados con datos reales de Formigal/Panticosa ni a validación del motor físico.

## Estado de implementación

- P0 ejecutivo: escenarios editables, registro de decisiones local y exportación JSON/CSV.
- P1 fuentes: catálogo, procedencia y adaptadores en evolución; cobertura variable por producto.
- Sentinel-2: PR #92 fusionada; adquisición/lectura COG probada en tres escenas temporales del mismo tile (dos con nubosidad alta); licencia/metadata y validación científica pendientes.
- ERHIN: 44 registros/22 sitios/2 campañas en dataset local (38 MEASURED, 6 UNREAD), sin coordenadas (periodo: campañas 2013/14; métrica: cobertura y QC; intervalo: dataset completo; fuente: data/erhin_field_campaign_2013_2014.json). PR #108 añade join exacto a GIS; probe live devolvió ROBOTS_UNVERIFIED, 0 GML, 0 matches y 0 puntos elegibles (periodo: probe CI 15-12-2026; métrica: GML/matches/puntos elegibles; intervalo: ejecución única; fuente: artefacto del workflow PR #108).
- ECMWF: adaptador IFS/AIFS/ENS fusionado; probe PR #93 descargó 9 GRIB2 en 3 ciclos distintos separados 6 h (14-12 18Z, 15-12 00Z y 06Z). Habilidad local y dependencia entre modelos aún requieren evaluación.
- Calibración: métricas, PAVA isotónica y corrección residual estratificada fusionadas en PR #95; no ajustadas con observaciones reales independientes. El motor actual sigue siendo baseline experimental de una capa y no calibrado; la implementación multicapa está especificada y asignada a issue #109.
- Producción: Railway en `DATA_MODE=public`, `INGESTION_SCHEDULER_ENABLED=true`, `PERSISTENCE_AUTO_INIT=false` y PostgreSQL como almacén durable. El frontend debe seleccionar el modo informado por `/api/health`; no inferir que la previsión meteorológica equivale a observación nivológica.

PR #92 (Sentinel-2), #93 (ECMWF), #95 (calibradores), #106 (gobernanza) y #108 (ERHIN GIS) están fusionadas. Los probes ECMWF descargaron tres ciclos, pero PR #114 repitió los de PR #93; no se han obtenido dos ciclos adicionales. El probe ERHIN no pudo verificar robots.txt y no obtuvo GML. Issues #98–#100, #109 y #110 cubren CLMS, ERHIN/ASTER, estados de pista, motor multicapa y series SAIH.

## Estado de gates científicos\n\nLa matriz vigente, con evidencia y condiciones de promoción de cada gate, está en [docs/agent/SCIENTIFIC_GATE_STATUS_2026-12-15.md](docs/agent/SCIENTIFIC_GATE_STATUS_2026-12-15.md). Ningún CI verde, conector disponible o deployment exitoso equivale a validación científica. Actualmente `DATA_READY`, `PRECALIBRATION_BACKTESTED`, `CALIBRATED`, `SEALED_OOS_EVALUATED` y `VALIDATED_FOR_SCOPE` no están superados.\n\n## Validación científica: definición de aceptación

1. Dataset de referencia con observaciones reales, trazables y comparables en tiempo, ubicación, cota y variable.
2. Protocolo congelado antes de abrir el test final.
3. Train/validation/test separados por temporada y bloques espaciales; impedir solapamiento de estación, escena o evento entre particiones incompatibles.
4. Comparación con persistencia, climatología, ERA5-Land y previsiones sin calibrar.
5. Reportar N, cobertura, sesgo, MAE, RMSE, CRPS, Brier, fiabilidad, IoU/F1 para cobertura, intervalos y skill frente a benchmarks.
6. Ablaciones para medir contribución de cada capa y degradación ante fuentes ausentes/stale.
7. Métricas por estación, cota, orientación, pendiente, horizonte y temporada; no extrapolar estratos insuficientes.

No publicar precisión, intervalos calibrados ni estados de apertura/seguridad sin esa evidencia. La ausencia de una medición no se transforma en cero.

## Ejecución local

Requisitos: Docker Engine, Docker Compose v2 y Python 3.

```bash
git clone https://github.com/DrRomanSalvador/NIEVE.git
cd NIEVE
./scripts/demo.sh
```

La demo local utiliza fixtures sintéticos y PostGIS local; no representa observaciones reales.

## Producción, seguridad y licencias

- Identificar la release por SHA; no atribuirle funciones de ramas no fusionadas.
- Mantener PERSISTENCE_AUTO_INIT=false y readiness de solo lectura; no ejecutar DDL/DML de prueba contra producción.
- No activar scheduler, conectores o endpoints geoespaciales sin gates de licencia, estabilidad y seguridad.
- Open-Meteo gratuito no se utiliza en un servicio comercial; requiere plan y endpoint comerciales autorizados.
- ECMWF Open Data requiere atribución y cumplimiento de CC BY 4.0.
- Sentinel/Copernicus, CNIG, MITECO, AEMET y SAIH se revisan por producto, licencia, términos, atribución, cuota y redistribución.
- OSM/OpenSnowMap es cartografía comunitaria, no GIS certificado de Aramón.

## Uso previsto

NIEVE es un MVP de plataforma predictiva preoperacional. El motor actual es un baseline experimental no calibrado; la plataforma integra fuentes y componentes de previsión, y el siguiente hito es sustituirlo por el motor multicapa, asimilar observaciones y validar con backtest OOS. La disponibilidad de cada variable, ámbito y horizonte depende de su fuente y del gate de validación correspondiente. Las salidas modeladas son apoyo técnico; no sustituyen inspección de campo, criterio nivológico ni protocolos de seguridad.

## NieveOps — planificación de demanda y recursos

La línea NieveOps aborda la decisión económica de planificar afluencia, capacidad, plantilla y turnos por estación, zona, actividad y horizonte. La especificación funcional, los datos requeridos y los límites están en [docs/OPERATIONS_DEMAND_WORKFORCE_SNOWMAKING.md](docs/OPERATIONS_DEMAND_WORKFORCE_SNOWMAKING.md).

La primera API stateless de planificación usa un baseline histórico por mismo día de semana y escenarios explícitos. Incluye prevalidación CSV sin persistencia, perfil estructural de calidad de datos y backtest cronológico expanding-window. No equivale a un forecast entrenado ni sensible a meteorología; no acredita ahorro ni optimiza turnos. Las capacidades y su validación se mantienen separadas del predictor nivológico y solo se consideran desplegadas tras CI y auditoría de release. La API queda cerrada por defecto y exige `NIEVE_OPERATIONS_API_KEY` con al menos 32 caracteres aleatorios; se transmite por `X-Operations-Key` y nunca debe exponerse en el frontend. Esta clave compartida es solo una barrera de piloto: no proporciona identidad individual ni aislamiento multiempresa. La integración web permanece deshabilitada hasta implantar autenticación por usuario, autorización por organización y gestión de sesión segura.


## Commercial distribution gate — 19-12-2026

The deployed `main` build is not certified for commercial distribution. The README's production snapshot records the legacy Open-Meteo public endpoint; Open-Meteo's Free hosted API is non-commercial only. This valuation branch excludes it from the commercial source registry, but the code-level guard has not been merged or tested on `main`. PR #191 is closed without merge and its checks failed. Do not treat this branch or the current production deployment as a commercially cleared release.

Aramón report, piste/lift status, map and webcam content remain link-only pending written commercial permission. AEMET, ECMWF Open Data and CLMS have commercial reuse paths with attribution, but their live ingestion/persistence/QA are not all verified. The predictor remains unvalidated on independent local snow-depth/ROS data.


### Formigal Weather multi-model snapshot
The expired local Formigal forecast snapshot has been removed. `GET /api/v1/operations/formigal-weather-snapshot` is protected by the existing operations API key and fetches `https://formigal-weather.onrender.com/published.json` on each request. It validates timestamps, coordinates, columns, model rows and physical ranges; it returns HTTP 503 if the feed is unavailable, malformed or older than six hours, with no stale local fallback. This is request-time retrieval, not a background scheduler. The portal declares CC BY 4.0, but its Open-Meteo API plan and authority for commercial redistribution are unknown; commercial reuse remains UNVERIFIED. Reported operational status is not independently verified.


## Persisted prediction history and exports

After the additive migration `20261221_003_forecast_run_provenance.sql` has been applied and PostgreSQL is ready:

- `GET /api/history?resort=formigal|panticosa&from=YYYY-MM-DD&to=YYYY-MM-DD&limit=100&offset=0` returns persisted model outputs. Date bounds are inclusive UTC calendar dates.
- `GET /api/history/export.csv?resort=formigal|panticosa` exports up to 500 records as UTF-8 CSV.
- `GET /api/history/export.pdf?resort=formigal|panticosa` exports up to 200 records as PDF.

The response links each forecast run to its immutable weather snapshot digest and the latest capture metadata when available. Older runs without a provenance relation return `weather_snapshot: null`; no provenance is inferred. The read endpoints use a read-only PostgreSQL transaction and fail with HTTP 503 when the required schema or database is unavailable. Empty history returns an empty result, not synthetic rows.

These records are model outputs, not piste observations, official opening status, avalanche assessments, or calibrated safety decisions. P10–P90 remains ensemble spread, not a calibrated prediction interval.
