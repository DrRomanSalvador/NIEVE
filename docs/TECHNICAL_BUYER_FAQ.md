# FAQ técnico para comprador — NIEVE

## 1. ¿Qué se contrata?
Un piloto técnico de evaluación de fuentes nivológicas públicas, procedencia y cobertura, en modo sombra y con presupuesto individual. No se contrata un sistema de operación de estación ni una predicción validada.

## 2. ¿Qué aporta P1?
Un panel de consulta y descubrimiento de fuentes públicas, con estados, procedencia y límites. Los conectores tienen capacidades distintas: consulta directa, recuperación de payload bruto, catálogo, histórico o ráster. No todas las fuentes son feeds continuos ni series normalizadas.

## 3. ¿Qué aporta P0?
Herramientas de escenarios hipotéticos, libro local de decisiones, exportación JSON/CSV y consulta determinista de evidencia. Los escenarios son entradas del usuario. El libro se almacena en el navegador, no en PostgreSQL, y no es multiusuario.

## 4. ¿Qué ámbito geográfico cubre?
El motor/modelado P0 está limitado a Formigal. P1 consulta fuentes cuya cobertura puede abarcar Formigal, Panticosa y cuenca del Gállego, siempre según el ámbito real de cada proveedor. Esto no equivale a predicción por pista para todas esas zonas.

## 5. ¿Qué previsión meteorológica utiliza?
El modo por defecto del código es DEMO sintético. Open-Meteo solo puede activarse para una prestación de pago con plan comercial, clave y endpoint customer-api.open-meteo.com. Es previsión, no observación de estación. La configuración efectiva de Railway no se declara sin lectura de runtime.

## 6. ¿El panel P1 alimenta el motor?
No de forma automática. La consulta de fuentes y el motor de escenarios son capas separadas. Un producto descubierto o consultado no se transforma en entrada predictiva por pista sin integración, validación y autorización específicas.

## 7. ¿Qué datos de nieve incluye?
Puede consultar boletines, campañas históricas, productos de cuenca, catálogos y fuentes de estación según disponibilidad. No hay serie independiente validada de espesor/densidad por pista. Un parte sectorial no es una medición individual por pista.

## 8. ¿El MDT o el satélite mide espesor de nieve?
No. MDT representa elevación del terreno desnudo. Las clases satelitales describen cobertura/estado del producto. Ninguno se convierte en espesor de nieve, estabilidad, apertura o seguridad por pista.

## 9. ¿Tiene mapa GIS oficial de la estación?
No consta un trazado GPS oficial y validado por pista. La capa comunitaria externa no se presenta como GIS certificado de Aramón ni se usa para inferir apertura.

## 10. ¿Qué evidencia científica independiente existe?
No consta backtest externo con observaciones independientes, partición temporal y métricas acordadas, ni calibración independiente por pista. Los cuantiles describen dispersión de simulaciones, no intervalos predictivos calibrados.

## 11. ¿Puede utilizarse para apertura, seguridad o aludes?
No. Las salidas no deben intervenir en apertura/cierre, tránsito, remontes, rescate, evaluación del peligro de aludes ni decisiones de seguridad u operación.

## 12. ¿Qué derechos tienen las fuentes?
Se revisan por proveedor y producto: licencia del dato, términos de API, atribución, redistribución, cuotas y uso comercial. Acceso público no concede automáticamente derechos comerciales. El parte de Aramón requiere revisión específica antes de reutilizarlo en un servicio de pago.

## 13. ¿Qué recibe el cliente?
Inventario de fuentes, revisión de consultas/productos recuperables, matriz de cobertura/frescura/ausencias, evidencias de procedencia e informe final. El alcance se acuerda por escrito antes del piloto.

## 14. ¿Cuánto cuesta y cuándo se firma?
No hay precio publicado ni aprobado en el repositorio. Se emite presupuesto tras delimitar alcance. El acuerdo actual es un borrador con campos pendientes y requiere revisión jurídica antes de firma o cobro.