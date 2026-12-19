# Propuesta condicionada de piloto — Formigal + Panticosa

**Precio propuesto:** 12.500 € + IVA.  
**Duración:** 6 semanas desde inicio efectivo y prerrequisitos completos.  
**Pago:** 50 % al inicio y 50 % contra aceptación de entregables.  
**Estado:** borrador comercial; no emitido ni firmado.

## Objetivo
Implantar un panel de información meteorológica y nivológica trazable para dos estaciones. No se vende un predictor validado: el piloto incluye integración, observabilidad de fuentes y, si hay dataset independiente autorizado, evaluación frente a persistencia y climatología.

## Alcance
- Dashboard Formigal y Panticosa con temperatura, precipitación, nieve y viento cuando existan datos.
- AIFS 15 días/6 h como objetivo de integración; 60 pasos nominales, sin interpolar horas ausentes y sujeto a disponibilidad/persistencia real.
- AEMET para observaciones y contraste de 48 h, separando estación puntual y predicción regional.
- CLMS como capa satelital independiente, con fecha, producto, resolución y QA; no equivale a espesor.
- CSV/PDF con procedencia, informes, soporte y formación.
- Estados por fuente y explicación de faltantes.
- Backtest solo con dataset independiente autorizado; si falta, informe «validación pendiente».

## Calendario
Semana 1: derechos, datos, alcance y aceptación. Semana 2: conectores AEMET/AIFS. Semana 3: CLMS y QA. Semana 4: panel y exportación. Semana 5: backtest si hay datos; si no, no evaluabilidad. Semana 6: formación, documentación y aceptación.

## Exclusiones
Integración Aramón sin permiso escrito; validación científica cerrada sin dataset; SLA de fuentes gratuitas; decisiones oficiales de apertura/cierre, seguridad o aludes; costes de proveedores o infraestructura no presupuestados.

## Prerrequisitos
Dataset histórico autorizado con fechas, unidades, QC e identificadores; responsable del cliente; criterios de aceptación; permisos y credenciales requeridos. Sin dataset, no se publican MAE/RMSE/ROS.

## Aceptación
Cada fuente requiere descarga real, metadatos y QA. Timeout/502 se etiqueta NO_VERIFICABLE. Exportaciones deben descargarse y reabrirse. La aceptación funcional no equivale a validación científica.
