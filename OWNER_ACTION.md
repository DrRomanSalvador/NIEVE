# OWNER_ACTION — PREDICTOR-REAL

Estado: BLOQUEADO. No fusionar ni desplegar.

## Acción del propietario
1. Crear/renovar una clave gratuita de AEMET OpenData desde el portal oficial.
2. Añadirla como variable secreta `AEMET_OPEN_DATA_API_KEY` en Railway, solo cuando se autorice una futura configuración de producción. No pegarla en GitHub, issues, commits ni conversaciones.
3. Confirmar que las estaciones solicitadas corresponden a los identificadores AEMET `9445L` y `9451F` mediante el inventario oficial y sus coordenadas antes de activar la comparación.

La clave no está configurada en el servicio Railway consultado. El código actual devuelve `UNAVAILABLE` cuando falta; todavía no está acreditado que los endpoints operen en modo degradado en producción.

## Trabajo técnico pendiente (no delegable a la clave)
- Implementar AIFS real hasta lead 360 h / 60 pasos de 6 h; el módulo ECMWF existente solo declara pasos deterministas hasta 120 h y no alimenta el predictor.
- Integrar `WeatherProvider` en la ruta real de predicción. Actualmente `main.py::_weather_uncached` llama directamente a `forecast_bundle` en `weather.py`.
- Normalizar AEMET observations/forecast con UTC, units, per-record `valid_time`, `lead_time`, quality y STALE > 2 h. El parser actual conserva `fint` como texto y no calcula STALE.
- Añadir estación Panticosa a `RESORTS` y validar endpoint/coords.
- Implementar CLMS como capa de valores raster/coverage, no solo catálogo. ERA5-Land/CERRA aún no tienen adaptadores de ingestión verificados.
- Añadir fixtures y tests: parser AIFS, 60 leads, AEMET STALE, contrato de ambas estaciones, integración sin red, build comercial con exclusión física de Open-Meteo Free.
- Ejecutar unit/integration CI con evidencia de ejecución y coste cero. El workflow PR existente ejecuta más que esos tests (incluye Postgres/PostGIS y browser E2E); no se ha disparado al no poder verificar cuota gratuita.
- No declarar captura 15 días/6 h, PDF/CSV de procedencia ni panel dual hasta que existan y se validen.

## Estado de entrega
- Rama: `feat/multisource-free-main-20261219`
- Producción Railway permanece conectada a `main`; no se ha cambiado el deploy automático.
- Sin PR, merge, despliegue, secretos ni cambios en producción.
- Gasto de esta intervención: 0,00 €.
