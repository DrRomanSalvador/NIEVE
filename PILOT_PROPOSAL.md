# NIEVE — Propuesta de piloto de validación e implantación

**Precio propuesto:** 12.500 € + IVA.  
**Duración:** 6 semanas desde el inicio efectivo y la entrega de los prerrequisitos.  
**Pago:** 50 % (6.250 € + IVA) al inicio; 50 % (6.250 € + IVA) contra aceptación de los entregables pactados.  
**Estado:** borrador comercial; no emitido, firmado ni aceptado.

## Objetivo
Implantar para Formigal y Panticosa un entorno de información de montaña que consolide fuentes públicas autorizadas, exponga su procedencia y permita revisar y exportar observaciones, previsiones y productos satelitales. El piloto incluye evaluación de datos y un informe de validación o de no evaluabilidad. No presupone un predictor científicamente validado.

## Alcance
- Dos estaciones: Formigal y Panticosa.
- Dashboard con tarjetas de temperatura, precipitación, nieve y viento cuando existan datos compatibles.
- AIFS con horizonte objetivo de 15 días y paso nominal de 6 horas, únicamente si el ciclo y los datos están disponibles y persistidos; no se interpolan horas ausentes.
- AEMET como observación/contraste de las últimas 48 horas, distinguiendo estación puntual de predicción regional.
- CLMS como capa satelital independiente; no se interpreta como espesor de nieve ni como medida a pie de pista.
- Trazabilidad por fuente: identificador, timestamp de adquisición/emisión, validez, unidad, cobertura, QC y estado.
- Exportación CSV/PDF con procedencia, sujeta a pruebas de descarga y reapertura.
- Informes, soporte durante el piloto y una sesión de formación/handover.
- Backtest frente a persistencia y climatología solo con dataset independiente autorizado entregado por el cliente. Si no existe, se entrega informe de validación pendiente, sin métricas predictivas.

## Plan de seis semanas
1. Prerrequisitos, inventario de datos, derechos, criterios de aceptación y baseline.
2. Conectores y trazabilidad AEMET/AIFS; prueba de disponibilidad real.
3. Capa CLMS, QA y panel de dos estaciones.
4. Exportaciones, informes y pruebas funcionales.
5. Backtest independiente si los datos autorizados están disponibles; en caso contrario, informe de no evaluabilidad.
6. Formación, documentación, correcciones acordadas y aceptación.

## Exclusiones expresas
- Integración, copia o redistribución de datos, mapas, estados de pistas/remontes o webcams de Aramón sin autorización escrita.
- Validación científica cerrada, calibración o afirmaciones de precisión si no existe dataset independiente suficiente.
- SLA de disponibilidad/frescura de fuentes públicas o gratuitas.
- Decisiones oficiales de apertura/cierre, seguridad, riesgo de aludes o recomendaciones operativas automatizadas.
- Costes de proveedores, licencias, infraestructura, servicios de terceros o trabajo fuera del alcance.

## Prerrequisitos del cliente
Acceso legítimo a datos históricos con fechas, unidades, identificadores espaciales, QC y permiso expreso para validación; responsable técnico y operativo; aprobación de criterios de aceptación; y permisos/credenciales cuando un proveedor los exija. Sin dataset autorizado, la validación queda pendiente.

## Aceptación
Se aceptarán los entregables documentales y funcionales enumerados en un anexo de pruebas firmado. Una fuente se considera integrada solo si existe respuesta real, metadatos de procedencia y evidencia de QA. Una respuesta vacía, timeout o 502 se clasifica NO_VERIFICABLE/UNAVAILABLE, nunca como dato cero. El backtest se acepta como ejecutado solo con dataset independiente identificado, autorizado, congelado y con resultados reproducibles.

## Condiciones
El precio y calendario son una propuesta comercial sujeta a contrato, revisión legal, impuestos aplicables, protección de datos, propiedad intelectual, seguridad y definición de aceptación. No constituye garantía de validación científica ni oferta vinculante.
