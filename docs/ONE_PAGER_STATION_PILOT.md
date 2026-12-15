# NIEVE — ficha del piloto P1 de datos públicos

**Posicionamiento:** piloto técnico de consulta, procedencia y evaluación de fuentes nivológicas públicas.  
**Ámbito:** motor P0 de Formigal; panel P1 de fuentes con cobertura variable que puede incluir Formigal, Panticosa y cuenca del Gállego.  
**Uso:** modo sombra; no interviene en la operación de la estación.

## Qué incorpora
- **AEMET:** boletines del Pirineo Aragonés con observaciones de Formigal-Sarrios (1.800 m) y Panticosa-Petrosos (1.850 m). El histórico climatológico diario requiere clave.
- **SAIH Ebro:** Canal Roya N003 y Bachimaña N004, valores actuales y resúmenes mensuales/anuales. La exportación de 15 minutos requiere cuenta.
- **CHE/MITECO ERHIN:** campañas de campo 2013–2014, informes semanales de cuenca disponibles en texto y GIS oficial de pértigas, telenivómetros y subcuencas.
- **Aramón:** parte público de Formigal de 26-12-2015 con datos sectoriales. Los derechos de reutilización comercial del PDF siguen sujetos a revisión.
- **Copernicus CLMS:** catálogo de metadatos de cobertura/estado de nieve; los rásteres no se descargan en esta versión.
- **ICEARAGON/IGEAR y CNIG/IGN:** catálogo WCS/WMS/ATOM, MDT y referencias LiDAR/ortofoto. El MDT05 CNIG permite consulta WCS con QA del ráster.

## Qué significa cada dato
Observación de campo, telemetría de estación, parte sectorial, producto ASTER de cuenca, clasificación satelital y elevación del terreno son categorías diferentes. No se convierten en espesor de nieve por pista. El MDT representa terreno desnudo; CLMS no mide espesor; ASTER/VAFN es modelado de cuenca.

## Qué entrega
Panel de fuentes públicas, consulta de históricos disponibles, procedencia, fecha de captura, estado de acceso/licencia, catálogo GIS oficial y consulta de MDT05 con CRS, NoData, resolución y hash. Las consultas son de solo lectura.

## Límites
No hay espesor medido en cada pista, calibración nivológica por pista, predicción validada de apertura, decisión de seguridad ni integración con SCADA, pisanieves, producción de nieve, agua, energía, ventas o finanzas internas. El GIS público no se presenta como trazado certificado de Aramón.

## Derechos y condiciones
Acceso público no equivale a derecho comercial. AEMET histórico, SAIH de alta frecuencia y rásteres CLMS tienen requisitos de clave/cuenta. El parte Aramón necesita revisión de reutilización. No se crean cuentas ni se aceptan términos por el cliente.

## Piloto propuesto
Evaluación técnica en modo sombra de 4–8 semanas: disponibilidad, frescura, cobertura, discrepancias y calidad de procedencia. La validación por pista requiere mediciones independientes, fechadas y comparables. Sin ellas no se afirma precisión científica ni se recomienda una decisión operativa. Precio por presupuesto individual tras delimitar el alcance; no existe tarifa aprobada en el repositorio. El acuerdo y los datos de las partes requieren cumplimentación y revisión jurídica antes de firma o cobro.

**Condición comercial:** presupuesto individual; contrato no firmable hasta completar partes, precio, impuestos, responsabilidades y revisión jurídica.
