# Propuesta condicionada de piloto — Formigal + Panticosa

**Precio indicativo:** 9.500–12.500 € + IVA si procede.  
**Duración estimada:** 8 semanas desde la aceptación de prerrequisitos.  
**Estado:** propuesta de alcance, no oferta emitida ni contrato aceptado.

## Objetivo

Construir y documentar una vista de datos meteorológicos y nivológicos trazables para dos estaciones, con conectores y fuentes cuyo uso comercial esté aprobado. El piloto incluye una fase de adquisición y validación; no presupone que el predictor esté validado.

## Alcance por hitos

1. **Derechos y datos (semana 1):** inventario de productos, licencias, permisos, responsables y contrato de tratamiento/uso.
2. **Conectores (semanas 2–3):** AEMET y ECMWF Open Data; CLMS solo para producto concreto con QA/licencia aprobados. Aramón permanece link-only sin autorización.
3. **Panel (semanas 3–5):** observación, forecast, satélite e histórico con fuente, timestamp, cobertura, QC y estado de frescura; variables ausentes explícitas.
4. **Exportación y trazabilidad (semana 6):** CSV/PDF con procedencia y checksum; aceptación mediante casos de prueba acordados.
5. **Validación (semana 7):** backtest temporal contra persistencia y climatología únicamente si se entregan datos independientes con derechos suficientes. Si no existen, informe de no evaluabilidad sin métricas inventadas.
6. **Entrega (semana 8):** documentación, riesgos, formación y handover.

## Entregables

- Panel Formigal/Panticosa con fuentes aprobadas.
- Registro de procedencia, frescura, cobertura y QC.
- Exportaciones CSV/PDF verificadas en entorno de aceptación.
- Informe de validación o informe de bloqueo por falta de ground truth.
- Inventario de licencias y derechos por producto.
- Manual y sesión de entrega.

## Precio y condiciones

- 9.500 €: integración acotada de fuentes aprobadas, panel y trazabilidad.
- Hasta 12.500 €: alcance completo anterior, exportaciones y backtest independiente si los datos se entregan a tiempo y los derechos están resueltos.
- No incluye cuotas de proveedores, licencias de pago, infraestructura adicional, trabajo de adquisición extraordinario, asesoría legal externa ni servicios de terceros.
- Gasto de ejecución de esta intervención: 0,00 €. Cualquier coste futuro requiere aprobación contractual separada.
- Pago, IVA, calendario exacto, protección de datos, propiedad de entregables y aceptación se fijarán en contrato.

## Prerrequisitos

- Dataset histórico del operador o de terceros con permiso explícito de validación y uso acordado.
- Autorización escrita de Aramón si se requiere integrar su parte, mapa, estados o webcams.
- Acceso a credenciales de AEMET/CDSE por canal seguro si son necesarias.
- Responsable técnico y operativo designado.
- Aceptación de que el producto no determina apertura oficial ni seguridad.

## Criterios de aceptación

Cada fuente debe superar derechos, descarga, procedencia, QA y cobertura acordada. El backtest debe utilizar temporadas separadas y baselines idénticos. Si no hay datos independientes, se acepta únicamente el informe de bloqueo; no se acepta una afirmación de validación.
