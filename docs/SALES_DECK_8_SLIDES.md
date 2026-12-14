# NivoFusion-Pyrenees (NIEVE) — deck comercial

## 1. El problema: datos operativos fragmentados
Las previsiones meteorológicas, los partes de nieve y los datos de catálogo tienen escalas, frecuencias y procedencias distintas. Una interfaz de evaluación necesita mostrar qué dato se utilizó, cuándo se capturó y qué falta.

**Propuesta:** una vista trazable para explorar escenarios en modo sombra. No automatiza decisiones operativas.

## 2. Qué es NIEVE
MVP experimental para explorar escenarios meteorológicos y nivológicos simplificados en Formigal. Combina previsión horaria, catálogo sectorial, indicadores físicos modelados y persistencia PostgreSQL/PostGIS.

**Modalidad comercial admisible:** piloto técnico de evaluación en modo sombra, sujeto a acuerdo específico.

## 3. Qué incluye esta entrega
- Interfaz web en español y ámbito Formigal.
- Cinco horizontes discretos: 24 h, 48 h, 72 h, 7 días y 14 días.
- Indicadores modelados de continuidad física y cribado ROS.
- Procedencia meteorológica, identidad de captura y estado de disponibilidad.
- Catálogo sectorial, esquema por sectores y mapa comunitario OpenSnowMap basado en OSM, etiquetado como externo y no oficial.
- Registro de capturas y SHA-256 canónico.\n- Herramientas ejecutivas P0: escenarios hipotéticos, libro local de decisiones, exportación JSON/CSV y consulta acotada de evidencia con abstención.

## 4. Qué no hace
- No decide ni predice apertura o cierre de pistas.
- No es un sistema de seguridad, peligro de aludes ni estabilidad del manto.
- No sustituye observaciones, partes oficiales ni criterio profesional.
- No incluye GIS oficial de Aramón, cartografía offline propia, DEM, Sentinel-1/2 ni carga de datos de estación. El mapa OSM externo no está vinculado al modelo ni acredita apertura.
- No dispone de geometría GPS individual validada ni calibración independiente de campo.\n- El libro de decisiones y los escenarios P0 son locales al navegador; no hay sincronización servidor ni simulación nivológica conectada.

## 5. Trazabilidad y límites de la evidencia
Cada snapshot meteorológico utiliza un SHA-256 canónico y cada captura tiene un capture_id distinto. La interfaz separa la hora de captura de la hora de referencia del pronóstico.

**Límite:** trazabilidad de una previsión no equivale a validación científica. Los cuantiles P10–P90 describen dispersión del ensemble; no son intervalos calibrados.

## 6. Cobertura y fuentes
Open-Meteo aporta previsión meteorológica solo con plan comercial, clave y endpoint `customer-api.open-meteo.com`; el endpoint gratuito no se utiliza. Sin configuración comercial, la aplicación queda en demostración sintética. No es una observación de estación. El parte público de Aramón aporta información sectorial cuando está disponible. Los nombres y la dificultad del catálogo son una transcripción; no certifican inventario completo. Las cotas heredadas son proxies internos no verificados y no se presentan como mediciones.

## 7. Piloto propuesto: 4–8 semanas en modo sombra
1. Preparar fuentes, licencias, geometrías y observaciones autorizadas.
2. Ingerir y revisar datos sin intervenir en decisiones de explotación.
3. Comparar escenarios con observaciones independientes fechadas cuando existan.
4. Evaluar completitud, emparejamiento temporal, discrepancias y disponibilidad.

Los umbrales se acuerdan antes del análisis. No se promete una cifra de precisión.

## 8. Decisión solicitada
Acordar responsable de datos, ámbito Formigal, protocolo, calendario, criterios de aceptación y condiciones comerciales. Precio, impuestos, entidad contratante y responsabilidades quedan por cumplimentar. El aviso legal y el acuerdo requieren revisión jurídica.
