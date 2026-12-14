# Ingesta multi-fuente oficial — estado técnico

## Alcance implementado

- Planificador FastAPI en segundo plano, con arranque no bloqueante y ciclo de meteorología cada 3 horas; descubrimiento satelital cada 48 horas.
- Open-Meteo: reutiliza `forecast_bundle`, exige 336 pasos horarios UTC y rechaza cualquier bundle sintético antes de persistirlo. Conserva el contrato de snapshot y delega la persistencia meteorológica obligatoria a `persist_weather_snapshot`.
- Observaciones normalizadas: escritura separada e idempotente en `normalized_observation`, clave única `(source_family, source_id, source_record_id)`, sin crear un `forecast_run` vacío.
- AEMET OpenData: consulta del BPA nivológico de Pirineo Aragonés (`arn1`) y del endpoint de observaciones convencionales cuando existe `AEMET_API_KEY`. Sin clave: `UNCONFIGURED_API_KEY`. Los payloads se recuperan y se fingerprintan, pero no se convierten en medidas normalizadas hasta validar el esquema, unidades, estaciones y campos.
- Copernicus STAC: búsqueda de metadatos de Sentinel-2 L2A y Sentinel-1 GRD en el bbox de referencia; filtro de nubosidad Sentinel-2 <= 40%; conserva product ID, adquisición, assets y fingerprint. No descarga los rásteres ni ejecuta NDSI/SCL o procesamiento radar.
- SAIH Ebro: adaptador HTTP opt-in por `SAIH_EBRO_FEED_URL`; sin URL de feed y contrato oficial verificados queda `UNCONFIGURED`. El portal oficial informa que los datos de tiempo real se publican cada 15 minutos, pero son provisionales y no constituyen datos oficiales hasta su revisión y aprobación por el Servicio de Hidrología. No se adivina endpoint ni se parsean magnitudes sin contrato.
- CNIG MDT02/MDT05: se expone el estado `UNCONFIGURED`; el resolver de hojas, descarga COG y verificación de CRS/datum no están implementados en este ciclo.
- API: `GET /api/ingestion/status` (lectura) y `POST /api/ingestion/run` (disparo manual protegido por `INGESTION_ADMIN_TOKEN`).
- Visor: panel de salud/frescura con estado de conectores, última consulta correcta, edad del dato y product/snapshot ID.

## Configuración

- `INGESTION_SCHEDULER_ENABLED`: por defecto `true`; permite deshabilitar el worker.
- `AEMET_API_KEY`: opcional. Ausente se informa, sin simular datos.
- `SAIH_EBRO_FEED_URL`: opcional y deliberadamente no preconfigurada hasta validar un feed público oficial concreto.
- `INGESTION_ADMIN_TOKEN`: si no existe, el endpoint POST de disparo permanece cerrado (403). No se necesita para el worker programado.

No se modificaron variables de Railway. El worker empieza tras un margen de 60 s para no condicionar el arranque/readiness a proveedores externos. Un único proceso mantiene un lock local; la deduplicación persistente se apoya en constraints existentes de PostgreSQL. En despliegues con varias réplicas, el lock local no es un lock distribuido: antes de escalar réplicas debe añadirse coordinación DB/lease o un scheduler externo único.

## Estados y significado

- `ONLINE`: consulta del proveedor completada; no significa que exista validación de campo.
- `DEGRADED`: la consulta falló, pero se conserva la última observación/producto exitoso y su edad.
- `UNAVAILABLE`: no hay éxito anterior disponible.
- `UNCONFIGURED`: falta clave o endpoint de configuración.
- `NO_NEW_SCENE`: búsqueda STAC válida sin escena coincidente en la ventana consultada.

## Límites no resueltos

1. Open-Meteo usa el selector de modelos por defecto del proveedor; no se ha forzado ni certificado ICON-D2, AROME o IFS para esta coordenada. La disponibilidad espacial de cada modelo depende de la cobertura del proveedor.
2. AEMET BPA y estaciones se recuperan como payload bruto; extracción estructurada y normalización de cotas/orientaciones/mediciones pendientes.
3. SAIH Ebro requiere confirmar un endpoint público oficial y su esquema/estaciones.
4. Copernicus se limita a descubrimiento STAC; descarga de activos, autenticación si aplica, lectura de B03/B11/SCL, máscaras y cálculo NDSI aún no se ejecutan automáticamente. Sentinel-1 GRD no se transforma en RTC por este worker.
5. CNIG: descarga y muestreo MDT02/MDT05 aún no están automatizados.
6. No se afirma que haya datos de estación ni calibración nivológica independiente.

## Pruebas

Los tests de `backend/tests/test_ingestion_scheduler.py` cubren fingerprint canónico, conservación de último dato ante degradación, AEMET sin clave, SAIH sin URL, STAC sin nuevas escenas, endpoint de estado, persistencia de 336 filas reales simuladas mediante mocks y rechazo de bundle sintético. Los mocks prueban contratos y ramas; no sustituyen una consulta real a proveedores ni una integración con PostgreSQL de producción.

## Fuentes documentales oficiales

- Open-Meteo Forecast API: https://open-meteo.com/en/docs
- AEMET OpenData: https://opendata.aemet.es/dist/
- Copernicus STAC: https://documentation.dataspace.copernicus.eu/APIs/STAC.html
- CNIG MDT02: https://centrodedescargas.cnig.es/CentroDescargas/catalogo.do?Serie=MDT02
- SAIH Ebro: pendiente de endpoint y contrato oficial verificados.

**Estado:** ingesta meteorológica programada y persistida implementada; conectores AEMET y Copernicus con descubrimiento/payload bruto; SAIH/CNIG sin ingestión automatizada. No presentar el conjunto como ingesta multi-fuente plenamente normalizada ni como sistema nivológico validado.
