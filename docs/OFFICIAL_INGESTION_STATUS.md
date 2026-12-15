# Ingesta multi-fuente oficial — estado técnico

## Alcance implementado

- Planificador FastAPI en segundo plano, con arranque no bloqueante y ciclo de meteorología cada 3 horas; descubrimiento satelital cada 48 horas. El worker solo arranca si INGESTION_SCHEDULER_ENABLED está activado.
- Open-Meteo: reutiliza `forecast_bundle`, exige 336 pasos horarios UTC y rechaza cualquier bundle sintético antes de persistirlo. Conserva el contrato de snapshot y delega la persistencia meteorológica obligatoria a `persist_weather_snapshot`.
- Observaciones normalizadas: escritura separada e idempotente en `normalized_observation`, clave única `(source_family, source_id, source_record_id)`, sin crear un `forecast_run` vacío.
- AEMET OpenData: consulta del BPA nivológico de Pirineo Aragonés (`arn1`) y del endpoint de observaciones convencionales cuando existe `AEMET_API_KEY`. Sin clave: `UNCONFIGURED_API_KEY`. Los payloads se recuperan y se fingerprintan, pero no se convierten en medidas normalizadas hasta validar el esquema, unidades, estaciones y campos.
- Copernicus STAC: búsqueda de metadatos de Sentinel-2 L2A y Sentinel-1 GRD en el bbox de referencia; filtro de nubosidad Sentinel-2 <= 40%; conserva product ID, adquisición, assets y fingerprint. No descarga los rásteres ni ejecuta NDSI/SCL o procesamiento radar.
- SAIH Ebro: adaptador HTTP opt-in por `SAIH_EBRO_FEED_URL`; sin URL de feed y contrato oficial verificados queda `UNCONFIGURED`. El portal oficial informa que los datos de tiempo real se publican cada 15 minutos, pero son provisionales y no constituyen datos oficiales hasta su revisión y aprobación por el Servicio de Hidrología. No se adivina endpoint ni se parsean magnitudes sin contrato.
- CNIG MDT05: conector WCS puntual y consulta de GeoTIFF con QA de CRS, NoData, resolución, rango de elevación y hash. PR #82 añade derivados de pendiente, orientación y bandas de elevación con máscara NoData. No es una ingestión programada ni mide nieve. MDT02 no se afirma como activo.
- API: `GET /api/ingestion/status` (lectura) y `POST /api/ingestion/run` (disparo manual protegido por `INGESTION_ADMIN_TOKEN`).
- Visor: panel de salud/frescura con estado de conectores, última consulta correcta, edad del dato y product/snapshot ID.

## Configuración

- `INGESTION_SCHEDULER_ENABLED`: el default del código es `false`; solo true/1/yes/on inicia el worker. [VERIFICADO] CI main #1559, job w42-audit, confirmó ingestion_scheduler_enabled=false en production.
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
5. CNIG MDT05 se consulta mediante WCS puntual y genera derivados topográficos; no hay ingesta programada ni asociación validada con geometrías oficiales de pista.
6. No se afirma que haya datos de estación ni calibración nivológica independiente.

## Pruebas

Los tests de `backend/tests/test_ingestion_scheduler.py` cubren fingerprint canónico, conservación de último dato ante degradación, AEMET sin clave, SAIH sin URL, STAC sin nuevas escenas, endpoint de estado, persistencia de 336 filas reales simuladas mediante mocks y rechazo de bundle sintético. Los mocks prueban contratos y ramas; no sustituyen una consulta real a proveedores ni una integración con PostgreSQL de producción.

## Fuentes documentales oficiales

- Open-Meteo Forecast API: https://open-meteo.com/en/docs
- AEMET OpenData: https://opendata.aemet.es/dist/
- Copernicus STAC: https://documentation.dataspace.copernicus.eu/APIs/STAC.html
- CNIG MDT02: https://centrodedescargas.cnig.es/CentroDescargas/catalogo.do?Serie=MDT02
- SAIH Ebro: pendiente de endpoint y contrato oficial verificados.

## Runtime de producción — 15 diciembre 2026

[VERIFICADO] CI main #1559, job w42-audit, confirmó build SHA adb0d6bc1fb819ac6a91fb22822eadcdcad2220e, readiness=ready, PERSISTENCE_AUTO_INIT=false, DATA_MODE=demo, INGESTION_SCHEDULER_ENABLED=false, ENABLE_GEOPROCESSING_API=false y commercial_forecast_configured=false. No se realizaron escrituras de prueba.

## ECMWF Open Data

[VERIFICADO] Adaptador IFS/AIFS integrado en PR #81, opt-in y separado del motor de nieve. CI exact-head #1539 descargó y validó tres productos GRIB2 del ciclo 2026-12-15 06:00 UTC. Solo hay un ciclo distinto; la puerta requiere tres y quedan dos. No hay migración NWP ni escrituras ECMWF en producción.

**Estado:** el worker meteorológico y el descubrimiento STAC están implementados pero desactivados por defecto; AEMET consulta payload bruto si hay clave; SAIH requiere feed configurado; CNIG MDT05 se consulta por WCS puntual y produce derivados topográficos; ECMWF tiene una prueba live de un ciclo y sigue opt-in. No presentar el conjunto como ingesta multi-fuente plenamente normalizada ni como sistema nivológico validado.
