# NivoFusion-Pyrenees (NIEVE) — P1 public-data pilot

## 1. El problema: fuentes públicas con escalas distintas
Los datos nivológicos públicos no forman una serie homogénea: hay observaciones puntuales, boletines de montaña, partes sectoriales, modelos de cuenca, clasificaciones satelitales y cartografía del terreno. NIEVE conserva su escala, fecha, procedencia y estado; no los convierte en una falsa medición por pista.

## 2. Qué es P1
P1 amplía el MVP P0 con un catálogo y una capa de consulta de fuentes públicas reales para Formigal, Panticosa y el entorno de la cuenca del Gállego. Las consultas son de solo lectura y muestran cobertura, disponibilidad y límites. No sustituye a los sistemas de Aramón ni decide apertura o seguridad.

## 3. Fuentes públicas incorporadas
- AEMET: boletín de montaña con observaciones nivológicas de Formigal-Sarrios (1.800 m) y Panticosa-Petrosos (1.850 m). El histórico climatológico diario de OpenData requiere una clave aportada por el titular.
- SAIH Ebro: consulta pública de Canal Roya (N003) y Bachimaña (N004), con valores actuales y resúmenes mensuales/anuales. La exportación histórica de 15 minutos requiere cuenta.
- CHE/MITECO ERHIN: campañas de campo 2013–2014, informes semanales de cuenca disponibles en texto (2018–2026) y cartografía oficial de pértigas, telenivómetros, subcuencas y glaciares.
- Aramón: parte histórico público de Formigal del 26-12-2015, con espesores y estados por sector. El acceso público al PDF no acredita por sí solo derechos de reutilización comercial.
- Copernicus CLMS: catálogo de metadatos de productos FSC/GFSC/SWS/WDS y fenología. El catálogo no descarga ni procesa los rásteres.
- ICEARAGON/IGEAR y CNIG/IGN: catálogo oficial WCS/WMS/ATOM, MDT y productos LiDAR/ortofoto; el MDT05 CNIG puede consultarse por WCS con control de CRS, NoData y resolución.

## 4. Qué mide cada fuente y qué no
Las campañas ERHIN son observaciones puntuales de campo. Los resultados ASTER/VAFN y las superficies innivadas son productos modelados a escala de cuenca. Las clases CLMS describen cobertura/estado satelital, no espesor de nieve por pista. El MDT es elevación del terreno desnudo, no superficie de nieve. La estación SAIH es una observación de estación, no una medición de todas las pistas. Estas categorías no se mezclan ni se espacializan artificialmente.

## 5. Derechos, disponibilidad y límites de integración
Cada fuente conserva su estado: disponible, descubierta, catálogo solamente, pendiente de clave/cuenta, no verificada o rechazada. AEMET histórico necesita clave; la exportación SAIH de alta frecuencia necesita cuenta; los rásteres CLMS necesitan acceso CDSE; los informes Aramón requieren revisión de derechos de reutilización. No se crean cuentas, no se aceptan términos y no se presume licencia comercial por el mero acceso público.

## 6. Qué entrega la plataforma
Panel de datos públicos, registro de fuentes, consultas con procedencia y estado de disponibilidad, series históricas que pueden parsearse con validación, catálogo GIS oficial y consulta de MDT05 con metadatos de resolución, CRS, NoData y hash. La capa es de lectura; no activa un scheduler ni escribe datos de producción.

## 7. Qué no demuestra P1
P1 no proporciona espesor medido en cada pista, un modelo de manto calibrado por pista, predicción validada de apertura, seguridad, estabilidad, riesgo de aludes ni integración con SCADA, pisanieves, ventas, producción de nieve, agua, energía o finanzas internas. Tampoco acredita que el inventario GIS público sea el trazado oficial de pistas de Aramón.

## 8. Piloto público en modo sombra
Propuesta de piloto técnico de evaluación de 4–8 semanas, en modo sombra. Se revisan disponibilidad, frescura, cobertura espacial/temporal, discrepancias entre fuentes y calidad de procedencia. La validación científica por pista exige observaciones independientes, fechadas y comparables; sin ellas no se publica una cifra de precisión. Precio por presupuesto individual tras delimitar alcance; no existe tarifa aprobada en el repositorio. El acuerdo requiere completar partes, precio, impuestos y responsabilidades, además de revisión jurídica antes de firma o cobro. Las decisiones operativas permanecen en la estación.
