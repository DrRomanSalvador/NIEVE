# Guion ejecutable de validación científica de NIEVE

**Corte de evidencia:** 24-12-2026 22:44:07 UTC  
**Estado global:** `NOT_SCIENTIFICALLY_VALIDATED`  
**Alcance:** Formigal y Panticosa. Este guion gobierna el trabajo de integración, la admisión de datos y la promoción de cualquier resultado a validado.

El inventario completo y legible por máquina está en `data/SCIENCE_VALIDATION_PLAN.json`. El código `backend/app/science_validation_gates.py` impide declarar validado un objetivo si faltan evidencias, trazabilidad o habilidad positiva frente a un baseline con el límite inferior del IC del 95 % por encima de cero. El código no calcula ni inventa skill: comprueba un expediente de evaluación generado por un proceso verificable.

## 1. Qué está integrado y qué significa realmente

| Componente | Evidencia actual | Estado científico |
|---|---|---|
| MET Norway, Formigal y Panticosa | 91 pasos por centro persistidos; modelo global ECMWF HRES distribuido por MET Norway, resolución aproximada 9 km | Ingesta real. No es previsión por pista ni skill validado |
| ECMWF IFS/AIFS | 6 ejecuciones y 1.116 valores persistidos en Neon | Persistencia parcial; falta cobertura de miembros/valid times y emparejamiento con observaciones |
| AEMET montaña | 5 días de previsión persistidos | Fuente real de previsión regional; no observación de estación |
| AEMET 9445L/9451F | Estaciones identificadas; sin clave en Render y sin valores utilizables | No disponible |
| CHE ERHIN | Resumen semanal de cuenca persistido | Dato real agregado; no equivale a espesor/SWE por pista |
| SAIH Ebro | 2 telenivómetros descubiertos; 0 lecturas disponibles en la última consulta | Degradado |
| Parte Aramón | 4 observaciones sectoriales en el último fetch | Ingesta de prototipo; derechos de reutilización no acreditados; no es dato por pista |
| Boletín de aludes Aragón | Adaptador CAAML; endpoint configurado devolvió HTTP 404; 0 boletines | No disponible; sin etiquetas de aludes |
| NOAA GFS 10 hPa | PR #312 desplegada: producto primario `gfs_0p25` llega al decodificador; último intento 22:24:48 UTC falla con `ValueError: not enough values to unpack (expected 3, got 1)`; 0 ejecuciones y 0 valores | Descarga del producto primario alcanzada; bloqueado por incompatibilidad ecCodes 2.50. PR #317 está fusionada en `a5011a1`; CI fast-ci, MVP y browser E2E pasan. Render aún sirve `1eeeeb4`, por lo que el arreglo está pendiente de despliegue y verificación live |
| NOAA CPC AO/NAO/PNA | PR #302 fusionada y verificada en Neon 22:24:37 UTC: ONLINE; 28.114 AO, 28.113 NAO y 28.113 PNA hasta 2026-12-22; SHA-256 por serie | Adquisición y persistencia JSONB verificadas; falta tabla diaria normalizada y validación predictiva. PR #317 está fusionada en `a5011a1` e incorpora refresco exitoso cada 24 h y bloqueo de petición de 15 min; aún no está activo en producción hasta el despliegue Render. Índices troposféricos, no diagnóstico SSW |
| CLMS / Sentinel | Catálogo y metadatos identificados | Sin pipeline raster local completo verificado |
| ICEARAGON/IGEAR | Descubrimiento de servicios | Sin descarga y QA de raster oficial verificados |

En Neon, el corte registra: 6 `nwp_forecast_run`, 1.116 `nwp_forecast_value`, 16 `continuous_feed_snapshots`; cero `normalized_observation`, `weather_snapshot`, `weather_snapshot_hourly`, `piste_prediction`, `erhin_observation`, `stratospheric_forecast_run` y `stratospheric_forecast_value`. Por tanto, aún no existe un conjunto emparejado real forecast-observación ni un archivo estratosférico utilizable.

## 2. Código científico que ya existe

- `backend/app/model_validation.py`: incluye MAE/RMSE/bias, POD/FAR/CSI de ocurrencia, Brier/BSS frente a climatología para el evento existente de pérdida de nieve, skill RMSE frente a referencia, partición temporal forward y holdout espacial. **Todavía no implementa CRPS/CRPSS ni intervalos de confianza bootstrap por tormenta/temporada ni verificación específica de aludes/SSW.** Es una biblioteca parcial, no prueba de skill.
- `scripts/independent_backtest`: pipeline de backtest independiente. El último informe versionado, de 17-12-2026, fue `NO_EVALUABLE`, con cero pares compatibles.
- `backend/app/multilayer_snowpack.py`: prototipo multicapa experimental aislado. No es un solver Crocus/SNOWPACK completo ni un predictor de producción calibrado.
- `backend/app/aragon_avalanche.py`: adquisición/parsing de boletín regional. No predice desencadenamiento, estabilidad local ni riesgo por pista.
- `backend/app/stratospheric_forecast.py`: adaptador NOAA GFS a 10 hPa y esquema de persistencia. No hay adquisición GRIB válida confirmada.
- `backend/app/phase5_validation.py`: valida formato de archivos piloto; no valida un modelo.
- `docs/validation/PISTE_PAIRED_DATASET_CONTRACT.md`: contrato de emparejamiento por pista, instante de emisión, instante objetivo y etiqueta del operador.

## 3. Secuencia obligatoria de ejecución

### S0 — Fuentes, términos y observabilidad

1. NOAA NOMADS GFS: adquisición, decodificación global de 10 hPa y persistencia del ciclo 00Z 25-12-2026 ya verificadas (60 diagnósticos: 15 leads × u/t/z-wave1/z-wave2, 1.440 puntos por lead). El reintento del mismo checksum falla por comparar `retrieved_at` como inmutable; PR #318 está fusionada en main y sus pruebas backend, PostgreSQL, PostGIS, Docker y E2E han pasado. Render aún sirve `de0a9d8`; comprobar el despliegue de `b941a91` y que el siguiente ciclo mantenga el estado DEGRADED_LAST_SUCCESS con los 60 diagnósticos persistidos.
2. NOAA CPC AO/NAO/PNA: adquisición y persistencia verificadas en Neon (28.114/28.113/28.113 valores diarios y SHA-256 por serie). El refresco de 24 h y bloqueo de 15 min están incluidos en el commit desplegado `de0a9d8`; comprobar la siguiente ejecución programada.
3. CAAML Aragón: fallback por siete idiomas oficiales desplegado, pero el snapshot actual sigue UNAVAILABLE/HTTP 404 y no hay payload parseado. Resolver endpoint oficial vigente antes de afirmar integración.
4. AEMET OpenData: estación e histórico siguen UNAVAILABLE por credenciales no configuradas en Render. Configurar credencial y comprobar 9445L/9451F, unidades, QC, latencia, cobertura histórica y atribución.
5. SAIH está DEGRADED y sin lecturas actuales verificadas; CHE ERHIN semanal está ONLINE como resumen modelado de cuenca. Falta persistir mediciones puntuales reales normalizadas y separar estrictamente observación, resumen y modelo.
6. Resolver licencia y redistribución por producto; acceso público no equivale a autorización comercial. La reutilización de Aramón sigue link-only/pendiente de permiso.

**Salida S0:** cada fuente tiene estado de runtime, último éxito, hash, versión, tiempos, soporte espacial/temporal, QC y estado jurídico. El catálogo no puede convertir `DISCOVERED` en `LIVE` por la mera existencia del adaptador.

### S1 — Archivo inmutable y armonización

- Persistir observaciones reales en `normalized_observation` con estación/sensor, coordenadas, elevación, variable, unidad, QC, tiempo de observación y recepción, incertidumbre, licencia y hash.
- Persistir cada ciclo NWP, miembro, variable, nivel, grid, lead y valid time antes de que se conozca el resultado. No sobrescribir revisiones.
- Descargar DEM y raster reales; validar CRS, datum vertical, resolución, NoData, QA y checksum.
- No unir puntos, cuencas, píxeles y pistas sin tolerancias espaciales/temporales explícitas. No convertir nieve satelital o reanálisis en observación in situ.

**Salida S1:** archivo reproducible de observaciones y forecasts con registros emparejables. Cero datos sintéticos en muestras de evaluación.

### S2 — Etiquetas independientes

- **Nevadas extremas:** fijar definición por variable, acumulación, ventana temporal, cota y región. Construir casos Filomena 2021 y otros eventos con pluviómetros/nivómetros y corrección de undercatch; conservar incertidumbre de medición.
- **Manto nivoso:** espesor, SWE, densidad, temperatura por capa, agua líquida, tipo/tamaño de grano y costras con fecha, instrumento, emplazamiento y QC.
- **Aludes:** inventario de eventos con tiempo, coordenadas e incertidumbre, tamaño, tipo, orientación, altitud, zona de salida/depósito y fuente; registrar también periodos/exposiciones sin evento. Los boletines regionales no sustituyen observaciones de evento.
- **Vórtice polar:** etiquetas formales de SSW según criterio meteorológico definido antes del test, usando reanálisis independiente. AO/NAO/PNA son covariables troposféricas y no etiquetas SSW.

**Salida S2:** definición de cada objetivo congelada y tamaño muestral suficiente según análisis de potencia.

### S3 — Modelos físicos y espaciales

- Inicializar el manto desde estado observado/analizado; modelar balance de masa y energía, partición lluvia/nieve, metamorfismo, asentamiento, fusión/recongelación, transporte por viento y lluvia sobre nieve.
- Comparar el modelo multicapa experimental con Crocus/SNOWPACK o referencias físicas reproducibles. Verificar conservación de masa/energía y sensibilidad.
- Derivar pendiente, orientación, curvatura, exposición y altitud de DEM oficial y geometría verificada.
- Mantener separados: meteorología, estado del manto, actividad de aludes, régimen estratosférico y operación de estación.

**Salida S3:** modelo versionado, entradas trazables, pruebas físicas y comparación independiente. No hay calibración local sin observaciones locales.

### S4 — Hindcast y baselines

- Comparar NIEVE con persistencia, climatología estacional y NWP bruto usando exactamente los mismos casos.
- Validación temporal por temporadas con rolling-origin/forward chaining; holdout final sellado antes de ajustar hiperparámetros.
- Para eventos raros, agrupar intervalos de confianza por tormenta/temporada y documentar prevalencia, falsos positivos y eventos no detectados.
- Ablation tests: cuantificar si 10 hPa, AO/NAO/PNA, satélite, terreno y modelos adicionales aportan skill incremental.
- Evaluar transferencia espacial por separado; Formigal no valida automáticamente Panticosa.

**Salida S4:** métricas fuera de muestra, N, cobertura, faltantes, lead time, resolución y IC del 95 %.

### S5 — Calibración y revisión independiente

Métricas según objetivo: MAE/RMSE/bias para magnitudes; CRPS/CRPSS y diagramas de fiabilidad para distribuciones; Brier/BSS para probabilidades; ROC/PR, sensibilidad, precisión, falsas alarmas y matrices de confusión para eventos. No calcular una métrica si la muestra/clases no lo permiten.

Implementar CRPS/CRPSS y los scores por objetivo que falten; estimar IC mediante bootstrap agrupado por tormenta/temporada. Calibrar solo con train/validation. Congelar el holdout. Exigir skill positivo frente al baseline y límite inferior del IC del 95 % mayor que cero, además de calibración, potencia estadística, manifiestos reproducibles y revisión científica independiente.

**Salida S5:** únicamente entonces el objetivo concreto puede pasar a `VALIDATED_FOR_SCOPE`.

### S6 — Operación sombra

Ejecutar sin autoridad operativa; registrar cada alerta, no-alerta, fallo de fuente, override humano y resultado posterior. Medir deriva, latencia, falsas alarmas y eventos omitidos durante un periodo representativo. No publicar recomendaciones de seguridad hasta evaluación prospectiva y gobernanza formal.

## 4. Objetivos y métricas primarias predefinidas

| Objetivo | Métrica primaria de skill vs baseline | Evidencia imprescindible |
|---|---|---|
| Nevadas extremas | CRPSS | Observaciones independientes de precipitación sólida/SWE, definición congelada del evento, archivo de ensembles, hindcast temporal y calibración |
| Estado del manto | CRPSS | Mediciones in situ de espesor/SWE/perfil, estado inicial, forzantes y validación temporal/espacial |
| Actividad de aludes | BSS | Inventario independiente de eventos y no-eventos, boletines y observaciones de campo, terreno validado, evaluación por temporada y revisión experta |
| Régimen estratosférico/SSW | BSS | Viento zonal medio 10 hPa a 60°N, temperatura/geopotencial polar, etiquetas SSW formales, hindcasts y baseline climatológico/persistencia |

La habilidad de predecir un SSW no implica habilidad de predecir una nevada extrema en Formigal. Esa relación debe evaluarse como un segundo objetivo regional con sus propios datos y métricas.

## 5. Limpieza de obsolescencia

- Los snapshots antiguos `weather_formigal` y `weather_panticosa` quedan fuera de la ruta operativa activa: son registros legacy sin disponibilidad; MET Norway es el feed operativo persistido. Se conservan por trazabilidad. PR #312 retira además las llamadas Open-Meteo de la planificación periódica porque ambos centros devolvieron HTTP 429; el adaptador manual y las pruebas se conservan para investigación no comercial.
- PR #304 está fusionada (commit `f51c75f`): sus diagnósticos acotados de respuesta no-GRIB forman parte de `main`. PR #305 está cerrada sin merge y sustituida por #306. PR #306 está fusionada y desplegada en `33cd0e8`. La prueba real confirmó que el producto secundario NOMADS `gfs_0p25b` sigue sin datos recientes; PR #312 cambia al producto primario `gfs_0p25`, cuyo inventario oficial incluye 10 hPa HGT/TMP/UGRD. La descarga primaria aún debe probarse.
- No borrar archivos de backtest, snapshots fallidos, manifests, hashes ni entradas del registro de fuentes por estar bloqueados: forman parte de la auditoría. Eliminar solo código demostrado como inalcanzable y sin consumidores, después de tests.
- El inventario `data/SOURCES_REGISTRY.json` debe conservar fuentes potenciales y distinguir descubrimiento, acceso, licencia, persistencia y validación.

## 6. Regla de promoción

`backend/app/science_validation_gates.py` y sus tests son el control ejecutable. Una salida solo pasa a `VALIDATED_FOR_SCOPE` si presenta todas las evidencias exigidas, hashes válidos, versión del modelo/código/dataset, periodo y N positivo, métrica primaria correcta, skill mayor que cero y límite inferior del IC del 95 % también mayor que cero. Si falta cualquier condición, el resultado es `NOT_VALIDATED`.

Este control no hace que el modelo sea científicamente válido por sí mismo; evita que se declare validado sin aportar el expediente requerido.
