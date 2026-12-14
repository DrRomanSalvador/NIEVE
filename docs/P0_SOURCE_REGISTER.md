# Registro P0 de fuentes y procedencia — NivoFusion-Pyrenees

Fecha de revisión del código: 15-12-2026. Este registro describe el alcance comprobado en el repositorio; no sustituye una auditoría contractual de licencias ni una lectura de configuración efectiva de Railway.

| ID | Fuente / conjunto | Uso en RC1 | Estado | Licencia y condición comercial | Límite |
|---|---|---|---|---|---|
| DEMO-SYNTHETIC | Datos sintéticos generados por la aplicación y fixtures CI | Modo por defecto de demostración | ACTIVO COMO DEMO | No son datos externos ni observaciones de estación | No usar para decisiones reales, calibración o evaluación de precisión |
| OPEN-METEO-COMMERCIAL | Endpoint `customer-api.open-meteo.com/v1/forecast` | Adaptador condicional | IMPLEMENTADO; CONFIGURACIÓN EFECTIVA NO VERIFICADA | Requiere plan comercial y clave. El endpoint gratuito queda excluido. Revisar términos y atribución vigentes antes de cada contrato | Aporta previsión meteorológica, no medición de estación. Sin clave y plan, no está activo |
| ARAMON-SNOW-REPORT | Parte público de nieve Aramón | Contexto de nieve sectorial cuando el adaptador lo obtiene | DISPONIBILIDAD VARIABLE; DERECHOS COMERCIALES NO VERIFICADOS EN ESTE REGISTRO | No se presume que la publicación pública conceda derecho de redistribución o uso comercial | Rango/parte sectorial; no es una medida individual de cada pista |
| AEMET-OPENDATA | AEMET OpenData / estaciones y boletines | No activo en RC1 | PENDIENTE | Requiere clave y revisión de términos del servicio y atribución para el producto concreto | No hay credenciales ni observaciones estructuradas activas verificadas |
| SAIH-EBRO | SAIH Ebro | No activo en RC1 | PENDIENTE | Endpoint, términos, licencia, estabilidad y permiso de reutilización pendientes | No hay feed configurado verificado |
| OSM / OpenSnowMap | OpenStreetMap vía visor OpenSnowMap embebido | Mapa comunitario externo centrado en Formigal; no integrado con las alertas ni el modelo | ACTIVO COMO VISOR EXTERNO | Datos OSM bajo ODbL con atribución; teselas OpenSnowMap bajo CC BY-SA. Revisar condiciones vigentes antes de redistribuir o almacenar datos | No es GIS oficial de Aramón; no acredita trazados oficiales ni apertura. No hay unión validada entre geometrías OSM y catálogo interno |
| COPERNICUS-S1-S2 | Catálogos Sentinel-1/2 | No incluido en la interfaz RC1 | NO ACTIVO EN RC1 | La política abierta de Copernicus debe comprobarse por producto y portal; no asumir que todo contenido de terceros comparte la misma licencia | No hay ráster procesado ni medición de espesor derivada |
| CNIG-DEM | Modelos digitales del terreno | No incluido en la interfaz RC1 | NO ACTIVO EN RC1 | Verificar licencia y metadatos del producto concreto antes de uso comercial | No hay DEM descargado, datum/unidades verificados ni muestreo de pistas en RC1 |

## Reglas de activación

1. Registrar proveedor, URL exacta, producto, versión, fecha de consulta y hash de los términos aplicables.
2. Separar licencia del dato, licencia de API, condiciones de redistribución, atribución, límites de tasa, SLA y derechos de uso comercial.
3. No activar una fuente hasta documentar los puntos anteriores y comprobar el endpoint con tres sondeos estables y esquema válido.
4. Una fuente meteorológica de previsión no se etiqueta como observación. Un boletín sectorial no se presenta como medición por pista.
5. Si faltan credenciales, permisos, términos o verificación técnica, el estado será PENDIENTE / NO VERIFICADO, nunca ACTIVO.
6. No convertir la ausencia de respuesta de una fuente en cero físico ni en ausencia de nieve, precipitación o riesgo.

## Evidencia operativa

- `GET /api/health`: modo y SHA de build informados por el proceso; el SHA puede ser NO_VERIFICADO.
- `GET /api/metadata`: modo de previsión y configuración comercial declarada por el backend.
- `GET /api/ingestion/status`: estado de conectores y planificador, si el endpoint responde.
- `GET /ready`: readiness de persistencia, no certifica disponibilidad de fuentes ni validez científica.

El panel P0 consulta estos endpoints en modo de solo lectura y muestra como no verificado cualquier estado que no pueda obtener. La lectura no demuestra que la fuente aporte datos actuales correctos, ni que su licencia permita un uso concreto.
\n\n### Cartografía comunitaria embebida\n\nEl visor incorpora OpenSnowMap mediante su mecanismo de inserción documentado. La capa se etiqueta como comunitaria y externa. Atribución visible: OpenStreetMap contributors (ODbL) y OpenSnowMap (CC BY-SA). El mapa no se presenta como GIS de Aramón, no se usa para inferir apertura y no se vincula a las alertas o predicciones de NIEVE. Documentación: https://www.opensnowmap.org/iframes/howto-embed.html y https://www.opensnowmap.org/iframes/data.html.\n