# NIEVE — MVP P0 + P1 de datos públicos

**Versión:** P0 ejecutivo + P1 de consulta de fuentes públicas.  
**Ámbito de datos:** Formigal, Panticosa y cuenca del Gállego, limitado por la cobertura declarada de cada fuente.  
**Modalidad:** piloto técnico de evaluación en modo sombra, sujeto a licencias, acuerdos y revisión jurídica.

## Propuesta
NIEVE reúne una capa ejecutiva P0 con una capa P1 de fuentes nivológicas públicas. P1 distingue observaciones de estación, mediciones de campo, partes sectoriales, productos modelados de cuenca, clasificaciones satelitales y GIS del terreno. Cada categoría conserva su escala, fecha, procedencia, estado de disponibilidad y restricciones.

## Fuentes P1
- AEMET: boletín de montaña con observaciones de Formigal-Sarrios (1.800 m) y Panticosa-Petrosos (1.850 m). Histórico climatológico diario pendiente de clave.
- SAIH Ebro: Canal Roya N003 y Bachimaña N004, valores actuales y resúmenes mensuales/anuales; exportación de 15 minutos requiere cuenta.
- CHE/MITECO ERHIN: campañas de campo 2013–2014, informes semanales de cuenca accesibles en texto y GIS oficial de pértigas, telenivómetros, subcuencas y glaciares.
- Aramón: parte público de Formigal de 26-12-2015, con información por sector. Los derechos de reutilización comercial del PDF requieren revisión.
- Copernicus CLMS: catálogo de metadatos FSC/GFSC/SWS/WDS y fenología; el ráster no se descarga ni procesa en esta versión.
- ICEARAGON/IGEAR: catálogo oficial WCS/WMS/ATOM de terreno, ortofoto y referencias LiDAR. No se han descargado payloads LiDAR/ortofoto desde el catálogo.
- CNIG/IGN: consulta WCS del MDT05 de terreno desnudo, con QA de CRS, NoData, resolución, rango de elevación y hash.

## Funciones
- Panel de fuentes públicas con disponibilidad y procedencia.
- Consulta de boletines, estaciones, campañas de campo, informes ERHIN, catálogos GIS y MDT05.
- Registro de fecha de consulta, fuente, escala, estado y limitaciones.
- Separación explícita de observaciones, productos modelados y catálogos sin descarga.
- Herramientas ejecutivas P0: escenarios hipotéticos, libro local de decisiones, exportación JSON/CSV y consulta determinista de evidencia.

## Límites científicos y operativos
No hay espesor medido en cada pista ni calibración nivológica por pista. Los productos ASTER/VAFN son modelado de cuenca; CLMS clasifica cobertura/estado; MDT05 mide elevación del terreno. Ninguno se transforma en espesor de nieve, apertura o seguridad por pista. El GIS público no se presenta como trazado certificado de Aramón. No se predice apertura, no se evalúa seguridad ni peligro de aludes y no se toman decisiones operativas.

## Límites de integración
No se integran SCADA, telemetría privada de pisanieves, producción de nieve, agua, energía, ventas, CRM, finanzas, turnos ni incidencias internas. No hay scheduler de ingesta ni persistencia multiusuario de la capa pública. Las consultas son de solo lectura.

## Derechos y requisitos
Acceso público no implica derecho comercial. AEMET histórico, SAIH de alta frecuencia y rásteres CLMS requieren clave/cuenta; el parte Aramón requiere revisión de derechos; los términos de cada producto CLMS se deben revisar por versión. No se crean cuentas ni se aceptan términos por el cliente. La activación comercial queda condicionada a la revisión de licencia, atribución, coste y estabilidad de cada fuente.

## Piloto propuesto
Evaluación técnica en modo sombra de 4–8 semanas. Se miden disponibilidad, frescura, cobertura espacial/temporal, discrepancias entre fuentes y calidad de procedencia. La validación por pista requiere observaciones independientes, fechadas y comparables. Sin ellas no se declara precisión científica ni se promete un resultado operativo.

## Material de entrega
- `release/NivoFusion-Pyrenees_Sales_Deck_8_Slides.pptx`
- `release/NivoFusion-Pyrenees_One_Pager.pdf`
- `release/NivoFusion-Pyrenees_Guia_Usuario_ES.pdf`
- `release/BUILD_MANIFEST.txt`

Las capturas de la guía son fixtures de CI y no evidencias de condiciones reales de estación. Los documentos comerciales son borradores y requieren completar precio, entidad, responsabilidades y acuerdo jurídico.
