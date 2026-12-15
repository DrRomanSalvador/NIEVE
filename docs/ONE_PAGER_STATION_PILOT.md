# NIEVE — ficha de piloto para estaciones

**Posicionamiento:** MVP experimental para explorar escenarios y evaluar trazabilidad en modo sombra.  
**Ámbito de esta entrega:** Formigal.

## Qué aborda

Las previsiones meteorológicas, los partes de nieve y los datos de catálogo tienen escalas, frecuencias y procedencias distintas. NIEVE los presenta con identificación de fuente, hora de captura y estado de disponibilidad.

## Fuente meteorológica y licencia

El modo por defecto es demostración sintética. Open-Meteo solo se activa con plan comercial, clave y endpoint `customer-api.open-meteo.com`; el endpoint gratuito no se utiliza. El cliente debe aportar o contratar una fuente con derechos comerciales suficientes para un piloto con previsión real.

## Qué hace

- Usa demostración sintética por defecto; consulta previsiones horarias de Open-Meteo únicamente con plan comercial, clave y endpoint autorizados, y conserva metadatos de captura.
- Presenta cinco horizontes discretos: 24 h, 48 h, 72 h, 7 días y 14 días.
- Calcula indicadores modelados de continuidad física y cribado de lluvia sobre nieve (ROS).
- Muestra observaciones sectoriales del parte público de Aramón cuando están disponibles.
- Expone procedencia, datos ausentes y estados no verificados.

## Qué no hace

No es un predictor validado de apertura, transitabilidad o seguridad. No estima peligro de aludes ni estabilidad del manto. No sustituye a la estación, los partes oficiales ni el criterio profesional. No dispone de calibración independiente por pista, cotas topográficas verificadas ni geometría GPS individual validada.

Panticosa, cartografía geográfica, mapa offline, DEM, Sentinel-1/2 y carga de datos de estación no forman parte de esta versión.

## Piloto propuesto: 4–8 semanas

1. Preparar fuentes, licencias, unidades y protocolo de calidad.
2. Ejecutar el visor en modo sombra, sin intervenir en decisiones de explotación.
3. Comparar escenarios con observaciones independientes y fechadas cuando la estación las facilite.
4. Evaluar completitud, emparejamiento temporal, discrepancias y disponibilidad.

Sin datos independientes comparables, el piloto evalúa funcionamiento técnico y trazabilidad, no validez científica ni precisión.

## Entregables y aceptación

Inventario de fuentes y licencias; registro de capturas; informe de cobertura; análisis de discrepancias por sector y horizonte; informe final. Los umbrales se acuerdan antes del análisis.

## Requisitos para comenzar

La estación designa un responsable y aporta únicamente observaciones y geometrías cuya cesión esté autorizada, con fecha, unidad, método y ámbito espacial.

**BORRADOR COMERCIAL:** entidad, precio, impuestos, responsables y condiciones quedan por cumplimentar. El aviso legal y el acuerdo requieren revisión jurídica antes de firma.
