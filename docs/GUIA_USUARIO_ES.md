# NIEVE — Guía de usuario P1: datos públicos

**Versión:** P0 + P1 de consulta de fuentes públicas.  
**Ámbito:** Formigal, Panticosa y cuenca del Gállego, limitado a la cobertura real de cada fuente.  
**Uso:** evaluación en modo sombra; no operación de estación.

## 1. Antes de empezar
Comprueba el indicador de conexión y la sonda `/ready`. Si la persistencia no está disponible, no interpretes una captura como completada. El SHA de build debe identificar una revisión concreta; «no verificado» no acredita el código.

## 2. Panel de datos públicos
Abre «Datos públicos» y consulta cada fuente por separado. La interfaz muestra disponibilidad, fecha, ámbito, cobertura, procedencia y restricciones. Los estados no son equivalentes:
- **AVAILABLE:** la consulta devolvió datos que superaron las validaciones implementadas.
- **DISCOVERED:** se ha localizado la fuente, pero no se ha validado su ingestión completa.
- **CATALOGUE_ONLY:** se ha consultado un catálogo; no se ha descargado el producto ráster.
- **LISTA_SIN_CLAVE:** la integración necesita una clave o cuenta que debe aportar el titular.
- **UNAVAILABLE / AUSENTE / NO VERIFICADO:** no hay respuesta o evidencia suficiente. No sustituyas la ausencia por cero.

## 3. AEMET
El boletín de montaña aporta observaciones nivológicas en estaciones identificadas, entre ellas Formigal-Sarrios (1.800 m) y Panticosa-Petrosos (1.850 m). Son observaciones de estación y no describen todas las pistas. El histórico climatológico diario de AEMET OpenData permanece pendiente de una clave aportada por el titular. No atribuyas a una estación un identificador EMA sin resolverlo en el inventario oficial.

## 4. SAIH Ebro
N003 Canal Roya y N004 Bachimaña ofrecen valores actuales y resúmenes mensuales/anuales. La exportación de gráficas históricas de 15 minutos requiere cuenta. Distingue la fecha/hora de observación de la fecha de consulta. La ausencia de una variable no significa que su valor sea cero.

## 5. CHE/MITECO ERHIN
Las campañas 2013–2014 contienen mediciones de campo en puntos identificados; conserva estación, fecha, unidad, nombre original y posibles conflictos entre fuentes. Los informes semanales de cuenca pueden incluir nieve, superficie innivada, equivalente de agua y VAFN. Los resultados ASTER/VAFN son modelado a escala de cuenca, no medición puntual ni espesor por pista. El GIS oficial describe la red de pértigas, telenivómetros, subcuencas y glaciares. MITECO publica ficheros SHP y GML INSPIRE a escala 1:25.000 y permite su reutilización gratuita con atribución. El probe automatizado de NIEVE no pudo verificar robots.txt y no descargó los GML; por tanto, el inventario aún no está ingerido en la aplicación. La geometría de red no es telemetría en tiempo real.

## 6. Archivo público de Aramón
El parte del 26-12-2015 contiene información sectorial de Formigal. Su escala es sector, no pista individual. La publicación accesible no implica automáticamente permiso de reutilización o redistribución comercial; el estado de derechos se mantiene separado.

## 7. Copernicus CLMS
El catálogo devuelve metadatos de productos de cobertura/estado de nieve. FSC/GFSC describen cobertura fraccional y SWS/WDS clases de estado. No son mediciones directas de espesor. En esta versión se consulta el catálogo; los rásteres no se descargan ni procesan. La descarga necesita acceso CDSE y revisión de términos del producto.

## 8. ICEARAGON/IGEAR y CNIG/IGN
El catálogo WCS/WMS/ATOM descubre MDT, ortofotos y referencias LiDAR. `CATALOGUE_ONLY` significa que no se ha descargado el ráster/LAS. El endpoint CNIG MDT05 puede devolver estadísticas de elevación del terreno con resolución, CRS, NoData y hash. Es terreno desnudo, no superficie de nieve ni espesor. No infieras pendientes de pista ni seguridad sin geometría oficial y validación.

## 9. Cómo interpretar mapas y escalas
No mezcles observaciones de estación, medidas de campo, modelos de cuenca, clasificación satelital y elevación del terreno. No asignes un valor de cuenca o píxel a una pista concreta. El GIS público no acredita por sí mismo el trazado oficial de Aramón ni el estado de apertura.

## 10. Estado de evidencia y límites de uso
La disponibilidad de un sensor, un catálogo o un enlace oficial no demuestra que sus datos se hayan descargado. Consulte [la matriz de gates científicos](agent/SCIENTIFIC_GATE_STATUS_2026-12-15.md) para el estado actualizado de ECMWF, SAIH, ERHIN, CLMS, topografía, Formigal y Panticosa. La release NieveOps desplegada no convierte el predictor de nieve en un servicio validado.

La identificación de las pértigas y telenivómetros en el inventario oficial acredita la existencia de la infraestructura y de sus recursos cartográficos, no que la serie histórica esté abierta, descargada o validada.


P1 no mide espesor en cada pista, no calibra un modelo nivológico por pista, no predice apertura, no evalúa seguridad ni peligro de aludes y no sustituye al personal de la estación. Las integraciones privadas (SCADA, pisanieves, producción de nieve, agua, energía, ventas y finanzas) no están incluidas. La plataforma es una herramienta de consulta y evaluación en modo sombra.
