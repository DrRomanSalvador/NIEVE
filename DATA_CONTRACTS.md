# DATA CONTRACTS — LIVE-ARAMON

## 1. Contrato común de procedencia

Cada dato que se muestre como observación o producto de proveedor debe incluir:

- `source_id`, proveedor, URL exacta y producto/endpoint.
- Referencia a licencia/condiciones y estado de autorización comercial.
- `retrieved_at` (UTC), `published_at` o `issued_at` si la fuente lo publica, y `valid_at`/periodo de validez.
- Cobertura geográfica y soporte espacial: estación, sector, pista, remonte, píxel o región.
- Variable, valor bruto, unidad original, valor normalizado y unidad normalizada.
- Hash SHA-256 del payload original o del documento autorizado.
- Método de extracción, versión del parser, QC, limitaciones y fallback.
- Estado de frescura: LIVE, STALE, DEGRADED, UNAVAILABLE, NOT_AUTHORIZED o NOT_CONFIGURED.

No se fabrica un `published_at` si el proveedor no lo proporciona. `retrieved_at` nunca se presenta como fecha de observación.

## 2. Contrato de estado operativo

Estados normalizados:
- `OPEN`: la fuente autorizada publica explícitamente abierto.
- `CLOSED`: publica explícitamente cerrado.
- `PREPARING`: publica explícitamente en preparación.
- `UNKNOWN`: valor ausente, ambiguo o no mapeable.
- `STALE`: dato histórico retenido cuya vigencia ya no está garantizada.
- `NOT_AUTHORIZED`: existe una fuente, pero no se ha acreditado derecho de ingesta/uso comercial.
- `UNAVAILABLE`: fuente autorizada no responde y no existe fallback válido.

La ausencia de un identificador de pista o remonte no implica cerrado. No convertir `null`, cadenas vacías, guiones o códigos desconocidos en cero ni en estado cerrado.

## 3. Contrato meteorológico

Separar:
- Observación de estación (valor medido, cota y ubicación del sensor).
- Predicción de montaña AEMET (texto/valores previstos para una región y fecha).
- Forecast numérico ECMWF (modelo, ciclo, lead time, grid cell, variable y unidad).
- Forecast Open-Meteo (solo cuando el plan comercial esté contratado; no usar Free API en este piloto).

No presentar predicción regional como medición por pista. No generar probabilidad de nieve si la fuente no publica probabilidad cuantitativa calibrada. Cota de nieve, temperatura, viento y precipitación conservan su semántica y altitud de referencia.

## 4. Contrato de nieve

Variables distintas:
- `snowfall_24h`: nieve nueva acumulada durante 24 h, cm; no es espesor total.
- `snow_depth`: espesor medido, cm; requiere sensor/campaña y fecha.
- `SWE`: equivalente en agua, mm o kg/m² según fuente; no convertir a profundidad sin densidad observada.
- `snow_cover_fraction`: porcentaje de cobertura superficial satelital; no es espesor.
- `snow_quality`: solo etiqueta textual publicada por una fuente autorizada.

AEMET Sarrios/Petrosos son puntos de observación. Sentinel/CLMS describe píxeles. ERHIN campañas describe puntos y fechas de muestreo. Ninguno se propaga a todas las pistas sin modelo espacial validado.

## 5. Contrato de almacenamiento e histórico

- `continuous_feed_snapshots` almacena el estado más reciente y último payload válido por fuente; **no es un historial inmutable de cada ejecución**.
- `weather_snapshot` y `weather_snapshot_capture` registran snapshots meteorológicos con identidad y captura.
- `normalized_observation` admite observaciones normalizadas con fuente, timestamp, licencia, hash y QC.
- El histórico de eventos operativos y cambios de pistas/remontes no se considera implementado mientras no exista una tabla append-only específica y un contrato de retención/restore verificado.
- Cualquier migración nueva requiere prueba en base aislada, backup restaurable y aprobación/ventana de mantenimiento antes de producción.

## 6. Comparación y frescura

La latencia se calcula solo si se conocen ambas marcas:
`latency_seconds = retrieved_at - published_at`.
Si la fuente no expone hora de publicación, reportar `retrieved_at` y declarar latencia de publicación como N/D. Cobertura:
`coverage = ids_with_valid_current_state / ids_in_authorized_inventory`.
El denominador solo puede ser un inventario completo y autorizado. Si el catálogo de pistas/remontes no tiene licencia o no está completo, cobertura = N/D, no 0 % ni 100 %.

## 7. Fallback

Orden por fuente, no por valor:
1. Último payload válido de la misma fuente, con etiqueta STALE y su timestamp original.
2. Fuente alternativa con licencia comercial y variable/soporte equivalente, explícitamente identificada.
3. `UNAVAILABLE` / `NOT_AUTHORIZED`.

Nunca sustituir nieve ausente por cero, estado ausente por cerrado, observación por forecast, espesor por cobertura satelital o dato de una estación por dato de pista.


## 8. Entidades y tablas objetivo para el piloto

Modelo lógico requerido (no todas estas tablas están implementadas en producción):
- `resorts`: id estable, nombre, operador, timezone, coordenadas de referencia.
- `sectors`: id, resort_id, nombre, geometría solo si hay licencia, fuente de geometría.
- `pistes` y `lifts`: id del operador, resort_id, sector_id, nombre, tipo, fuente y estado de autorización.
- `source_registry`: source_id, URL, licencia, commercial_use, refresh_interval, coverage, fallback, enabled.
- `ingestion_runs`: run_id, source_id, started_at, finished_at, result, error, payload_sha256, parser_version.
- `weather_observations`: source_id, resort/estación, variable, raw_value, normalized_value, unit, observed_at, retrieved_at, QC.
- `snow_observations`: source_id, station/sector, variable (snowfall_24h/snow_depth/SWE/snow_cover), raw/normalized, unit, valid_at, retrieved_at, QC.
- `piste_status_events` y `lift_status_events`: entidad, estado anterior/nuevo, fuente, published_at, ingested_at, payload_hash.
- `forecasts`: source_id, model, cycle, lead_time, valid_at, variable, value, unit, grid/support, QC.
- `alerts` y `alert_deliveries`: dedup_key único, regla, valores, fuente, validez, estado, canal, delivery_id y errores.
- `audit_log`: actor, role, action, resource, timestamp, request_id; sin secretos.

Las tablas de eventos, alertas y auditoría deben ser append-only o usar historial versionado; actualizaciones/correcciones se registran como nuevos eventos, no borran el anterior. No se aplica esta migración a producción en esta PR.

## 9. Estado actual del esquema

La base existente contiene snapshots de feeds, snapshots meteorológicos y registros normalizados con procedencia. `continuous_feed_snapshots` es un upsert de último estado y último éxito, no historial inmutable de cada polling. No se ha verificado en producción un esquema completo de resorts/sectores/pistas/remontes/alertas/audit-log ni una restauración de backup. Por eso el histórico operativo de 7 días y la auditoría de cambios siguen BLOCKED.


## 10. AEMET hourly station observations

Station IDs and support:
- Formigal-Sarrios: `9445L`, 1800 m, 42.762500, -0.3927778.
- Panticosa-Petrosos: `9451F`, 1850 m, 42.704444, -0.275278.

Variables from the AEMET hourly table: air temperature (°C), wind direction and speed (km/h), gust direction and speed (km/h), precipitation (mm), pressure (hPa), pressure trend (hPa) and relative humidity (%). Each row stores raw source cells, normalized values, station ID, observed_at (official station time converted to UTC), fetched_at, source URL and QC disclaimer.

Coverage is the last 24 hours published by AEMET, not a seven-day archive. AEMET warns that some stations may transmit later than hourly and that real-time QC does not guarantee error-free data. The station is a point observation; no interpolation to pistes or sectors. This feed is meteorology, not snow depth or snow quality.


## 11. AEMET daily weather summaries

For each station, retain up to the seven daily summaries published by AEMET with `date`, `tmax_c`, `tmin_c`, `tmean_c`, `gust_kmh`, `max_wind_kmh`, `precipitation_00_24_mm`, raw row, source URL and `fetched_at`. Missing days/columns remain null and are not imputed. This is meteorological station history only; it is not seven-day snow-depth, snow-quality, piste-state or lift-state history. Season-to-date comparison is not provided by this endpoint.
