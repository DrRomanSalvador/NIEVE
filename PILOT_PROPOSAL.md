# Propuesta de piloto NIEVE — Grupo Aramón (borrador condicionado)

**Estado:** propuesta comercial preliminar; no es una oferta aceptada ni un compromiso de rendimiento.  
**Precio propuesto:** **9.500 €** (tratamiento de IVA, facturación, viajes y condiciones de pago por acordar).  
**Duración:** 8–12 semanas desde la recepción y aceptación de los datos y la designación de responsables.  
**Ámbito:** una estación o un sector, elegido conjuntamente; una temporada histórica completa con datos suficientes.

## Objetivo
Determinar, con datos del operador y un protocolo acordado antes del análisis, si los componentes de NIEVE aportan información útil y medible para el seguimiento del manto y la planificación técnica. El piloto valida una hipótesis; no promete una predicción operativa.

## Entregables
1. Dashboard configurado para el ámbito, periodo, horizonte y fuentes acordados, con procedencia y estado de calidad visibles.
2. Informe de validación reproducible: cobertura, MAE/RMSE de profundidad si existen observaciones comparables, métricas ROS solo si hay etiquetas de evento suficientes, comparación con persistencia y climatología, incertidumbre y limitaciones.
3. Manual de uso y sesión de transferencia/formación.
4. Paquete de datos derivados/exportables y registro de incidencias del piloto, sujeto a derechos y contrato.

## Datos que debe aportar el cliente
Series fechadas de profundidad de nieve, meteorología y, si están disponibles, producción de nieve y pisado; unidades, zona horaria, identificador de estación/sensor/sector, metadatos de ubicación/cota, controles de calidad y permiso escrito para tratamiento durante el piloto. La geometría de pistas y los estados operativos se incorporan solo si el cliente acredita derechos y los facilita.

## Criterios de éxito (se congelan antes del backtest)
- Integridad y trazabilidad de datos documentadas; ninguna ausencia convertida en cero.
- Backtest temporal fuera de muestra frente a persistencia y climatología, con el mismo conjunto de casos y observaciones.
- Métricas, N, cobertura, sesgo y límites reportados por variable/horizonte; no se fija umbral de skill sin acordarlo con el cliente.
- Dashboard y manual aceptados mediante prueba de usuario.
- Si no hay datos suficientes o derechos válidos, el resultado será BLOCKED / plan de validación, no una validación positiva.

## Exclusiones
No incluye sistema de seguridad, predicción oficial, recomendación de apertura/cierre, garantía de disponibilidad, integración en procesos críticos, cobertura de todas las estaciones, sensores, compra de datos, operación 24/7, soporte anual ni sustitución de sistemas existentes.

## Dependencias y condiciones de inicio
Firma de contrato y anexo de tratamiento de datos cuando proceda; responsable técnico del cliente; datos históricos y diccionario; autorización de fuentes; definición de estación/sector; acceso de prueba. El calendario se desplaza si cualquiera de estos elementos se retrasa.

**Revisión legal:** pendiente; esta propuesta no debe firmarse ni enviarse como oferta vinculante sin revisión contractual, fiscal y de propiedad intelectual.
