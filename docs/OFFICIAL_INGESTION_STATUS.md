# Ingesta multi-fuente oficial — estado técnico

## Alcance implementado

- Planificador FastAPI en segundo plano. El ciclo meteorológico está programado cada 3 horas y el descubrimiento satelital cada 48 horas, pero el worker solo se inicia cuando INGESTION_SCHEDULER_ENABLED está activado.
- Open-Meteo: reutiliza forecast_bundle, exige 336 pasos horarios UTC y rechaza cualquier bundle sintético antes de persistirlo. Conserva el contrato de snapshot y delega la persistencia a persist_weather_snapshot.
- Observaciones normalizadas: escritura separada e idempotente en normalized_observation, clave única (source_family, source_id, source_record_id), sin crear un forecast_run vacío.
- AEMET OpenData: consulta del BPA nivológico de Pirineo Aragonés (arn1) y del endpoint de observaciones convencionales cuando existe AEMET_API_KEY. Sin clave: UNCONFIGURED_API_KEY. Los payloads se recuperan y se fingerprintan, pero no se convierten en medidas normalizadas hasta validar esquema, unidades, estaciones y campos.
- Copernicus STAC: búsqueda de metadatos de Sentinel-2 L2A y Sentinel-1 GRD en el bbox de referencia; filtro de nubosidad Sentinel-2 <= 40%; conserva product ID, adquisición, assets y fingerprint. El worker no descarga rásteres ni ejecuta NDSI/SCL o procesamiento radar.
- SAIH Ebro: adaptador HTTP opt-in por SAIH_EBRO_FEED_URL; sin URL de feed y contrato oficial verificados queda UNCONFIGURED. No se adivina endpoint ni se parsean magnitudes sin contrato.
- CNIG MDT05: existe un conector público WCS separado en public_dem.py que descarga y valida un GeoTIFF bajo límites de tamaño, resolución, CRS y NoData. No forma parte del ciclo programado de ingesta ni atribuye nieve al terreno.
- API: GET /api/ingestion/status (lectura) y POST /api/ingestion/run (disparo manual protegido por INGESTION_ADMIN_TOKEN).
- Visor: panel de fuentes públicas, estado de conectores, frescura y procedencia.

## Configuración

- INGESTION_SCHEDULER_ENABLED: el default del código es false. Solo true/1/yes/on inicia el worker. [VERIFICADO] El job w42-audit de CI main #1543 leyó /api/metadata tras desplegar SHA b5393e045d04d5d6d3b79437fa36fc49b0f18e9f y confirmó ingestion_scheduler_enabled=false en production.
- AEMET_API_KEY: opcional. Ausente se informa, sin simular datos.
- SAIH_EBRO_FEED_URL: opcional y deliberadamente no preconfigurada hasta validar un feed público oficial concreto.
- INGESTION_ADMIN_TOKEN: si no existe, el endpoint POST de disparo permanece cerrado (403). No se necesita para el worker programado.

El worker espera 60 segundos antes del primer ciclo para no condicionar el arranque/readiness a proveedores externos. Un único proceso mantiene un lock local; la deduplicación persistente se apoya en constraints existentes de PostgreSQL. En despliegues con varias réplicas, el lock local no es distribuido: antes de escalar réplicas debe añadirse coordinación DB/lease o un scheduler externo único.

## Estados y significado

- ONLINE: consulta del proveedor completada; no significa que exista validación de campo.
- DEGRADED: la consulta falló, pero se conserva la última observación/producto exitoso y su edad.
- UNAVAILABLE: no hay éxito anterior disponible.
- UNCONFIGURED: falta clave o endpoint de configuración.
- NO_NEW_SCENE: búsqueda STAC válida sin escena coincidente en la ventana consultada.

## Límites no resueltos

1. Open-Meteo usa el selector de modelos por defecto del proveedor; no se ha forzado ni certificado ICON-D2, AROME o IFS para esta coordenada. La disponibilidad espacial depende de la cobertura del proveedor.
2. AEMET BPA y estaciones se recuperan como payload bruto; extracción estructurada y normalización de cotas/orientaciones/mediciones pendientes.
3. SAIH Ebro requiere confirmar un endpoint público oficial y su esquema/estaciones.
4. Copernicus se limita a descubrimiento STAC en el worker; descarga de activos, lectura de B03/B11/SCL, máscaras y cálculo NDSI aún no se ejecutan automáticamente. Sentinel-1 GRD no se transforma en RTC por este worker.
5. El conector CNIG MDT05 es una consulta WCS puntual con QA del ráster, no una ingestión programada ni un DEM de todas las pistas.
6. No se afirma que haya datos de estación ni calibración nivológica independiente.

## Pruebas

Los tests de backend/tests/test_ingestion_scheduler.py cubren fingerprint canónico, conservación del último dato ante degradación, AEMET sin clave, SAIH sin URL, STAC sin nuevas escenas, endpoint de estado, persistencia de 336 filas mediante mocks y rechazo de bundle sintético. Los mocks prueban contratos y ramas; no sustituyen una consulta real a proveedores ni una integración con PostgreSQL de producción.

## Fuentes documentales

- Open-Meteo Forecast API: https://open-meteo.com/en/docs
- AEMET OpenData: https://opendata.aemet.es/dist/
- Copernicus STAC: https://documentation.dataspace.copernicus.eu/APIs/STAC.html
- CNIG MDT05 WCS: https://servicios.idee.es/wcs-inspire/mdt
- SAIH Ebro: endpoint y contrato oficial específico pendientes de verificación.

## Runtime de producción — 15 diciembre 2026

[VERIFICADO] CI main #1543, job w42-audit, realizó GET de solo lectura a /api/health, /ready y /api/metadata. Build SHA b5393e045d04d5d6d3b79437fa36fc49b0f18e9f; readiness=ready; PERSISTENCE_AUTO_INIT=false; DATA_MODE=demo; INGESTION_SCHEDULER_ENABLED=false; ENABLE_GEOPROCESSING_API=false; commercial_forecast_configured=false. No se realizaron escrituras de prueba.

## ECMWF Open Data — separado del worker

[VERIFICADO] PR #81 integró un adaptador opt-in separado para IFS determinista, AIFS Single y ensemble IFS de 50 miembros. CI exact-head #1539 ejecutó una descarga completa de solo lectura del ciclo 2026-12-15 06:00 UTC: tres productos GRIB2, esquema y valores finitos. Esto acredita una sola fecha/ciclo distinto, no estabilidad temporal ni habilidad predictiva. La puerta requiere tres ciclos distintos; quedan dos. La bandera ECMWF_OPEN_DATA_ENABLED tiene default false. No hay migración NWP aplicada en producción, no se escribieron datos en producción y el adaptador no alimenta el motor de nieve.

**Estado:** el worker meteorológico y el descubrimiento STAC están implementados pero desactivados por defecto; AEMET consulta payload bruto si hay clave; SAIH requiere feed configurado; CNIG MDT05 se consulta mediante un conector WCS puntual; ECMWF tiene una prueba live de un ciclo y sigue opt-in. No presentar el conjunto como ingesta multi-fuente plenamente normalizada ni como sistema nivológico validado.
