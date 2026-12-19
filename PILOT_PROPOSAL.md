# NIEVE — propuesta de piloto técnico en modo sombra

**Estado:** propuesta comercial; no es una oferta vinculante ni un compromiso de prestación hasta contrato firmado y revisión jurídica.  
**Precio propuesto:** **9.500 €**.  
**Duración:** **8–12 semanas** desde la recepción y aceptación de los datos.  
**Ámbito cerrado:** una estación, **Formigal-Sarrios (candidata, pendiente de aceptación del cliente)**, y una temporada histórica, **2025/26**. No incluye otras estaciones ni extensión automática a otras temporadas.

## 1. Objetivo

Determinar, con datos autorizados y observaciones independientes, si la integración de fuentes y los componentes experimentales de NIEVE aportan información técnicamente útil frente a referencias simples. El piloto valida cobertura, calidad de datos, trazabilidad y capacidad de evaluación; no promete precisión predictiva ni mejora operativa.

La estación y temporada propuestas son una hipótesis de alcance. No se afirma que exista ya una serie histórica 2025/26 utilizable para Formigal-Sarrios. El cliente debe confirmar la estación, la disponibilidad, la titularidad y el derecho de uso de cada dataset antes del inicio.

## 2. Alcance y exclusiones

Incluye una estación, una temporada histórica, un entorno de evaluación aislado y funcionamiento en modo sombra. La unidad de evaluación será la estación y el soporte real de cada variable; no se atribuirán mediciones puntuales a pistas individuales.

Quedan fuera: operación en tiempo real, automatización de apertura/cierre, seguridad, rescate, peligro de aludes, decisiones de explotación, SLA operativo, cobertura de todo el dominio, todas las estaciones, GIS oficial por pista no entregado, integración con sistemas de control del cliente y garantía de precisión o ahorro.

## 3. Entregables

1. Dashboard de piloto configurado para la estación y fuentes efectivamente autorizadas.
2. Informe de validación con cobertura, calidad, N emparejado, faltantes, MAE, RMSE, sesgo y comparación contra persistencia/climatología; métricas ROS solo si existen etiquetas de evento válidas.
3. Manual de uso y sesión de transferencia/formación.
4. Registro de procedencia, licencias, cambios y última actualización.
5. Exportación de resultados e incidencias cuando la función supere pruebas de aceptación. Las funciones de carga cliente, roles, exportación e historial no se consideran entregadas hasta que estén implementadas y probadas en la rama de release.

## 4. Datos que debe facilitar el cliente

Exportación histórica 2025/26 de profundidad de nieve, meteorología, producción de nieve y pisado, si existen y si su cesión está autorizada. Cada fichero debe incluir identificador de estación/sector, timestamp y zona horaria, variable, unidad, método/instrumento, QC, coordenadas/CRS y metadatos de licencia. Para ROS se requiere definición del evento, ventana temporal y etiqueta observada independiente. Se acordará un responsable de datos.

## 5. Método y aceptación

Antes de puntuar se congelarán: variables, horizonte, exclusiones, umbrales de eventos, splits temporales, criterios de calidad y reglas de aceptación. Se validarán encoding, unidades, rangos, huecos, duplicados, timestamps, CRS y procedencia. El modelo se comparará sobre exactamente los mismos pares contra persistencia y climatología.

Criterios de entrega: (a) inventario de datos y licencias; (b) informe reproducible con N y métricas o declaración INSUFFICIENT_DATA; (c) discrepancias y limitaciones documentadas; (d) dashboard/manual correspondientes al alcance aceptado; (e) revisión técnica final. No se fija un umbral de skill sin preregistro y acuerdo del cliente. Si faltan datos o derechos, la validación queda BLOCKED; no se sustituyen por simulaciones.

## 6. Precio y calendario

Precio propuesto cerrado: **9.500 €** por el alcance descrito, sujeto a impuestos, contratación, calendario de pagos y revisión jurídica. No incluye suscripciones de terceros, desplazamientos, hardware, licencias de datos de pago ni desarrollos fuera de alcance. Cualquier coste adicional requerirá aprobación escrita.

El plazo de 8–12 semanas empieza cuando estén firmados el acuerdo y los anexos de datos, se hayan recibido los ficheros y se haya superado la puerta de licencias/calidad. Un bloqueo de datos suspende el calendario.

## 7. Riesgo y responsabilidad

**Aviso visible:** “Modelo experimental; no sustituye avisos oficiales ni decisiones de seguridad”. NIEVE es una herramienta de evaluación y apoyo analítico. El cliente mantiene todos sus procedimientos y decisiones operativas. Revisión jurídica, privacidad, responsabilidad, propiedad intelectual y tratamiento de datos: **CONDICIONAL / PENDIENTE**.

## 8. Estado actual

El repositorio contiene un dashboard y componentes experimentales, pero no acredita todavía un backtest de espesor de nieve ni de ROS para Formigal-Sarrios. El backtest independiente del pipeline de forecasts/observaciones devuelve NO_EVALUABLE con 0 pares. El benchmark histórico ERHIN disponible mide acumulación anual agregada 2008–2013 y no valida profundidad de nieve por hora/día, evolución del manto ni pistas. Por tanto, esta propuesta no presenta NIEVE como predictor validado ni producto operativo.
