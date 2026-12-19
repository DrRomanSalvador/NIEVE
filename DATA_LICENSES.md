# Registro de licencias y derechos de datos — NIEVE

**Corte:** 19-12-2026. Este registro distingue licencia identificada de disponibilidad técnica y de derecho efectivo para el uso concreto del piloto. La presencia de una URL pública no equivale a autorización de reutilización comercial.

| Fuente | Datos / cobertura | Licencia o términos identificados | Estado para el piloto comercial | Limitaciones y decisión |
|---|---|---|---|---|
| ECMWF Open Data, subconjunto público IFS/AIFS | Forecast público en los parámetros/ciclos incluidos en el catálogo | CC BY 4.0 más Terms of Use ECMWF; uso comercial permitido para el subconjunto Open Data con atribución | CONDITIONAL — eligible subset only | Conservar atribución, modificaciones y disclaimer. No confundir Open Data con productos restringidos, servicios de entrega ni archivo histórico no disponible. Verificar campos, ciclo, cobertura y términos del producto descargado. |
| MITECO / ERHIN — inventario cartográfico de pértigas y telenivómetros | Localización de instrumentos y cartografía nacional | La página oficial declara uso libre y gratuito con atribución: © Ministerio para la Transición Ecológica y el Reto Demográfico | PASS — cartography only | El inventario ubica sensores; no aporta series temporales ni medidas. La condición no se extiende automáticamente a informes, tablas de campo, sensores o productos distintos. |
| AEMET OpenData | Catálogo de datos meteorológicos abiertos; cobertura y campos dependen del producto/estación | API pública y marco de reutilización identificado; condiciones y precios por producto según resolución aplicable | CONDITIONAL — product terms pending | No asumir que una serie histórica de espesor está disponible ni que todo producto tiene idénticas condiciones. Revisar resolución/condiciones del producto concreto, atribución, API key y disponibilidad antes de activarlo. |
| Copernicus Sentinel | Sentinel-1/2 y Service Information | Acceso y uso abierto bajo marco legal UE, sujeto a limitaciones excepcionales y sin garantía | CONDITIONAL — product provenance pending | No hay garantía de calidad/adecuación. Registrar producto, fecha, procesamiento, resolución, QA, atribución y posibles derechos de terceros. No convierte imágenes en mediciones de espesor. |
| Copernicus Land Monitoring Service (CLMS) | FSC, SWE y productos de estado de nieve | Términos de producto/documentación específicos; verificar versión concreta | BLOCKED — product terms snapshot required | No reutilizar hasta capturar y revisar condiciones exactas del producto descargado. No convertir FSC o clase wet-snow en espesor de nieve. |
| Open-Meteo Free/Open Access | Forecast meteorológico | Uso no comercial únicamente; datos CC BY 4.0 no eliminan la restricción de uso comercial del servicio gratuito | BLOCKED — excluded from commercial pilot | No utilizar para demo promocional, piloto o actividad empresarial. |
| Open-Meteo Commercial API | Forecast meteorológico en endpoint de cliente | La suscripción comercial concede licencia comercial y clave para customer-api.open-meteo.com | BLOCKED — no subscription/key verified | Solo activar tras contrato/plan, clave y endpoint del cliente; no se ha verificado plan ni clave en Railway. |
| Parte público/archivo histórico Aramón | Partes por sector y estados históricos de pistas/remontes | Acceso público localizado; derechos de reutilización comercial no establecidos | BLOCKED — excluded | No extraer, redistribuir ni usar como base de demo comercial hasta autorización escrita o términos inequívocos. |
| Datos históricos del cliente | Profundidad, meteorología, producción de nieve, pisado y etiquetas de evento | Debe acreditarse por contrato/anexo la titularidad o licencia y finalidad permitida | BLOCKED — not received | Requiere autorización, procedencia, unidades, QC, periodo, retención y restricciones de publicación. |

## Atribuciones mínimas

- ECMWF: “This service is based on data and products of the European Centre for Medium-Range Weather Forecasts (ECMWF)”; enlazar CC BY 4.0 e indicar modificaciones y disclaimer oficial.
- MITECO ERHIN cartography: “Fuente: © Ministerio para la Transición Ecológica y el Reto Demográfico”.
- Open-Meteo comercial (solo tras suscripción): “Weather data by Open-Meteo.com” y enlace a su licencia/condiciones.
- Copernicus: atribución y condiciones de producto aplicables a cada descarga.

## Fuentes oficiales consultadas

- ECMWF Open Data: https://www.ecmwf.int/en/forecasts/datasets/open-data
- ECMWF Terms: https://apps.ecmwf.int/datasets/licences/general/
- MITECO Programa ERHIN: https://www.miteco.gob.es/es/cartografia-y-sig/ide/descargas/agua/programa-erhin.html
- AEMET OpenData: https://www.aemet.es/es/datos_abiertos/AEMET_OpenData
- Copernicus Sentinel data licence: https://cds.climate.copernicus.eu/licences/ec-sentinel
- Open-Meteo terms: https://open-meteo.com/en/terms
- Open-Meteo pricing/commercial licence: https://open-meteo.com/en/pricing

La verificación de una licencia no demuestra que el dato se haya descargado, que cubra la estación/temporada ni que exista skill predictivo. Actualizar este registro con URL exacta, fecha de consulta, versión, checksum y condiciones por cada dataset realmente usado.
