# Derechos de datos — matriz de uso comercial

| Fuente | Estado | Uso admitido en este corte | Bloqueo |
|---|---|---|---|
| AEMET OpenData | CONDITIONAL | Observaciones de estación y productos de montaña sujetos a nota legal, atribución y condiciones del producto | Capturar términos del endpoint/producto y demostrar ejecución |
| ECMWF Open Data AIFS/IFS | OK_COMMERCIAL (subset aplicable) | Reutilización comercial bajo CC BY 4.0, con atribución y disclaimer | Adaptador/persistencia NWP productiva y prueba de consumo por predictor |
| Copernicus CLMS FSC/GFSC/Wet-Dry | CONDITIONAL | Uso sujeto a política Copernicus y condiciones de producto, atribución y QA | Raster específico, versión, metadata, QA y descarga no acreditados |
| Sentinel-1/2 | CONDITIONAL | Datos Sentinel abiertos según aviso legal y atribución | No equivale a licencia de cualquier producto derivado o portal; QA/processing pendientes |
| ERA5-Land/CERRA | OK_COMMERCIAL (producto Copernicus aplicable) | Reanálisis histórico con atribución; contexto/forzantes | No observación actual ni ground truth; adquisición comercial directa y versión a registrar |
| MITECO ERHIN GIS | OK_COMMERCIAL (datasets GIS especificados) | Inventario cartográfico con atribución MITECO | No extiende derechos a series de campaña/telemetría |
| ERHIN campañas/series | CONDITIONAL | Solo producto concreto con derechos y metadatos comprobados | Ficheros/series brutas y términos no acreditados |
| CHE-SAIH | CONDITIONAL | Solo con términos del export específico confirmados | Históricos personalizados/licencia de redistribución pendientes |
| Aramón reportes/mapas/webcams/estados | BLOCKED | Enlace externo únicamente | Autorización comercial escrita pendiente |
| Open-Meteo Free API | BLOCKED | No usar en build comercial | Condiciones no comerciales |
| Open-Meteo de pago | BLOCKED bajo presupuesto actual | Ninguno | No hay plan/clave; coste excluido por presupuesto 0,00 € |

## Regla de build comercial

- No importar ni ejecutar el adaptador Open-Meteo Free en el camino comercial.
- Aramón debe permanecer como enlace externo, sin extracción, caché, copia ni redistribución.
- Cada dato debe conservar proveedor, URL, producto, licencia, atribución, timestamps, hash, versión de parser, QC y soporte espacial.
- Si no se conoce licencia del producto concreto, la variable queda desactivada.
- El almacenamiento en NIEVE no sanea derechos de origen.
