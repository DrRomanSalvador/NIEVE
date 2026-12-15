# NIEVE — MVP comercial de evaluación en modo sombra

**Versión base:** 0.6.1.  
**Ámbito incluido:** Formigal.  
**Modalidad comercial admisible:** piloto técnico de evaluación en modo sombra, sujeto a acuerdo específico y revisión jurídica.

## Propuesta

NIEVE reúne previsión meteorológica, parte sectorial de nieve, catálogo de Formigal, indicadores modelados y trazabilidad de capturas en una interfaz española. Su utilidad demostrable en esta fase es explorar escenarios y revisar la procedencia y disponibilidad de los datos.

## Fuente meteorológica y licencia

El modo por defecto es demostración sintética. La previsión Open-Meteo solo se activa si se configura una clave de plan comercial y el endpoint `customer-api.open-meteo.com`. El endpoint gratuito queda bloqueado. Los datos se atribuyen bajo CC BY 4.0 junto a su presentación. La presencia efectiva de la clave en Railway no se afirma sin lectura de runtime. Referencias oficiales: https://open-meteo.com/en/pricing y https://open-meteo.com/en/terms. Para un piloto con previsión meteorológica real, el cliente debe aportar o contratar una fuente con derechos comerciales suficientes.

## Incluido en esta entrega

- Visor web en español con resumen de eventos, filtros y cinco horizontes discretos.
- Adaptador Open-Meteo comercial, habilitado solo con plan, clave y endpoint autorizados; en caso contrario, demostración sintética identificada como tal.
- Parte público de nieve Aramón cuando está disponible, con alcance sectorial.
- Catálogo de Formigal con nombres y dificultad transcritos del parte público.
- Indicadores modelados de continuidad física y cribado ROS.
- Identidad de snapshot y captura, SHA-256 canónico y comparación cuando existe historial.
- Readiness de persistencia y estado de conexión.
- Esquema por sectores y mapa comunitario externo OpenSnowMap (OSM) con atribución; no es GIS oficial ni está vinculado a las alertas del modelo.

## Fuera de alcance

- Scheduler de ingesta automática desactivado y router geoespacial no montado por defecto.

- Panticosa: no se incluye por falta de cotas individuales verificadas y configuración meteorológica admitida para ese ámbito.
- GIS oficial de Aramón, cartografía offline propia y geometrías GPS verificadas. El mapa comunitario OpenSnowMap se muestra como fuente externa OSM y no acredita apertura.
- DEM, Sentinel-1/2 y procesamiento de píxeles en la interfaz principal.
- Carga de ficheros de estación/Fase 5.
- Apertura/cierre, estado operativo, transitabilidad, seguridad, estabilidad del manto o peligro de aludes.
- Validación científica independiente, calibración por pista o backtest externo.

## Estado de evidencia

Los registros del catálogo no certifican inventario oficial completo. Las cotas heredadas son proxies internos no verificados y no se presentan como mediciones. No hay geometría GPS individual validada ni longitudes verificadas por pista. El parte de nieve tiene alcance sectorial. Los cuantiles P10–P90 describen dispersión del ensemble y no son intervalos predictivos calibrados.

Los datos sintéticos se reservan a fixtures de CI/demo y no se presentan como observaciones reales. La interfaz oculta magnitudes absolutas cuando el estado inicial es sintético.

## Piloto propuesto

Duración orientativa: 4–8 semanas, exclusivamente en modo sombra. La estación designa responsables y facilita únicamente datos autorizados, fechados y documentados. Los entregables propuestos son inventario de fuentes, informe de cobertura, registro de capturas, análisis de discrepancias y evaluación de funcionamiento técnico.

Sin observaciones independientes comparables no se evalúa validez científica ni precisión. Los criterios cuantitativos se acuerdan antes del análisis y no se prometen resultados.

## Condiciones comerciales

Proveedor, entidad contratante, precio, impuestos, calendario, responsables, tratamiento de datos, licencias y responsabilidad deben cumplimentarse en el acuerdo específico. `docs/LEGAL_DISCLAIMER.md` y `docs/PILOT_AGREEMENT_DRAFT.md` son borradores para revisión jurídica; no están aprobados para firma.

## Material de entrega

- `release/NivoFusion-Pyrenees_Sales_Deck_8_Slides.pptx`
- `release/NivoFusion-Pyrenees_One_Pager.pdf`
- `release/NivoFusion-Pyrenees_Guia_Usuario_ES.pdf`
- `release/BUILD_MANIFEST.txt`

Las capturas de la guía proceden de Playwright/CI y están identificadas como fixtures; no representan condiciones reales de estación.


## Herramientas ejecutivas P0 añadidas

La interfaz incorpora un registro editable de escenarios basados en entradas del usuario, un libro local de decisiones con timestamp UTC y hash SHA-256 del contenido, exportación JSON/CSV y una consulta determinista de evidencia del sistema con enlaces a endpoints y abstención cuando no hay respaldo. La exposición neta es una resta aritmética de importes introducidos por el usuario; no es una previsión financiera ni una estimación de pérdidas.

**Límites:** escenarios y decisiones se almacenan solo en el navegador; no hay sincronización servidor, autenticación, firma electrónica ni ledger inmutable. La consulta de evidencia no es un asistente generativo/RAG. El esquema por sectores no es un mapa geográfico y no hay geometría GPS individual verificada. Detalle de uso: [P0_EXECUTIVE_TOOLS.md](P0_EXECUTIVE_TOOLS.md). Inventario de procedencia: [P0_SOURCE_REGISTER.md](P0_SOURCE_REGISTER.md).
