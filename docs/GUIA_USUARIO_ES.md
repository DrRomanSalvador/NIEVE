# Guía de usuario — NIEVE

**Versión:** MVP de evaluación en modo sombra.  
**Ámbito:** Formigal.  
**Uso previsto:** exploración de escenarios y revisión de procedencia; no operación de estación.

## 1. Antes de empezar

Comprueba que el indicador de conexión responde y que el banner de persistencia no muestra un error. La sonda `/ready` debe devolver HTTP 200 para considerar disponible la persistencia. Si devuelve HTTP 503, no interpretes resultados ni fuerces una simulación.

El SHA de build aparece en el pie de página. Si muestra «no verificado», no atribuyas la sesión a una revisión concreta del código.

## 2. Qué revisar hoy

La sección «Hoy» resume los eventos disponibles para el ámbito seleccionado. Revisa primero el estado de conexión, la fuente meteorológica y la fecha de captura. El modo por defecto es sintético; Open-Meteo solo aparece activo con plan comercial, clave y endpoint autorizados. Si está activo, sigue siendo previsión y no observación de estación.

La comparación con la captura anterior solo aparece cuando existe historial suficiente. La ausencia de comparación no significa que no haya cambios.

## 3. Catálogo y sectores

El catálogo de esta versión se limita a Formigal. Los nombres y la dificultad proceden de una transcripción del parte público de Aramón. La presencia de un registro no acredita que el inventario sea completo ni que la pista esté abierta.

Las cotas, longitudes y geometrías individuales no están verificadas. No deben utilizarse como mediciones topográficas ni para derivar condiciones operativas.

Panticosa no forma parte de este MVP porque no se dispone de cotas individuales verificadas y de una configuración meteorológica admitida para ese ámbito.

## 4. Horizontes e indicadores

El visor presenta cinco horizontes discretos: 24 h, 48 h, 72 h, 7 días y 14 días. El control no interpola valores intermedios.

La continuidad física y el cribado ROS son indicadores modelados. No son mediciones, probabilidades calibradas en campo ni instrucciones de apertura o cierre. Los cuantiles P10–P90 describen dispersión del ensemble y no son intervalos predictivos calibrados.

Si el estado inicial es sintético, la interfaz oculta magnitudes absolutas y muestra únicamente cambios relativos cuando están disponibles. Los datos sintéticos son fixtures de demostración, no observaciones.

## 5. Procedencia y captura

Abre «Datos y procedencia» y, si necesitas más detalle, expande «Detalles técnicos». Allí se separan la hora de captura, el primer instante del pronóstico y los identificadores técnicos.

Los identificadores de captura sirven para trazabilidad; no demuestran por sí mismos que la fuente sea exacta o que el modelo esté validado.

## 6. Esquema y geometría

La vista por sectores es un esquema de catálogo, no un mapa geográfico. Esta versión no incorpora geometrías GPS verificadas ni cartografía externa. No mide distancias, pendientes ni recorridos.

## 7. Errores y estados no disponibles

- **Sin conexión:** no se ha podido obtener una respuesta; no asumas que los datos anteriores siguen vigentes.
- **Persistencia no disponible / HTTP 503:** la petición de predicción no debe interpretarse como completada.
- **Sin observación sectorial:** no sustituyas la ausencia por cero.
- **Geometría no disponible:** el esquema no representa posiciones reales.
- **Fuente sintética:** identifica el resultado como demostración y no como dato de estación.

## 8. Límites de uso

NIEVE no está validado para apertura, cierre, transitabilidad, seguridad, estabilidad del manto ni peligro de aludes. No sustituye los partes oficiales, los procedimientos de la estación ni el criterio de profesionales competentes. El MVP se ofrece exclusivamente para evaluación técnica en modo sombra.
