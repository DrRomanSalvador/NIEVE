# Estado de fuentes y trazabilidad

| Fuente | Estado funcional verificado | Lo que falta |
|---|---|---|
| AEMET 9445L / 9451F | Adaptadores y documentación de observación horaria presentes en commit desplegado | Ingesta backend observada en serie, timestamp por dato, latencia, cobertura y forecast 48 h operativo |
| AEMET montaña | Parser/adaptador regional diario documentado | No confundir boletín diario con forecast horario 48 h; ejecución y freshness en producción |
| ECMWF AIFS | Código/probes históricos de Open Data registrados en el repo; licencia comercial CC BY 4.0 para subset aplicable | Persistencia de GRIB/valores y consumo por predictor en producción |
| CLMS | Catálogo OData y fichas de productos registrados; metadata discovery | Descarga raster, QA, checksum, almacenamiento, visualización y latencia |
| ERA5-Land / CERRA | Documentados como reanálisis históricos | Adquisición versionada; no etiquetar como observación o forecast live |
| Aramón | Link-only | Autorización escrita antes de ingestión |
| Open-Meteo Free | Bloqueado para uso comercial | No incluir en build comercial |

## Campos obligatorios por registro

`source_id`, proveedor, producto, URL, licencia, atribución, `retrieved_at`, `published_at`/ `issued_at` si existe, `valid_at`, variable, valor bruto, unidad, valor normalizado, soporte espacial, checksum, versión parser, QC y estado LIVE/STALE/DEGRADED/UNAVAILABLE/NOT_AUTHORIZED.

No calcular latencia publicación→ingesta si la marca de publicación no está disponible. No interpolar ni convertir ausencia en cero.
