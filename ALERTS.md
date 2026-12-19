# ALERTS — LIVE-ARAMON

## Estado de implementación

**BLOCKED para envío operativo por email.** No se ha verificado un servicio de correo saliente configurado, una lista de destinatarios autorizada ni un sistema de deduplicación persistente para alertas operativas de dos estaciones. No se enviará correo de prueba a terceros ni se crearán credenciales.

## Tipos previstos

- `PISTE_STATUS_CHANGED`: cambio OPEN/CLOSED/PREPARING publicado por fuente Aramón autorizada.
- `LIFT_STATUS_CHANGED`: cambio de estado de remonte publicado por fuente autorizada.
- `SNOW_DEPTH_CHANGED`: cambio superior al umbral acordado en una misma estación/sector/sensor y unidad.
- `FRESH_SNOW_FORECAST`: previsión de precipitación/nieve de AEMET/ECMWF, con región, periodo y fuente.
- `RAIN_ON_SNOW_CONTEXT`: lluvia prevista/observada coincidente con presencia de nieve observada; no etiqueta de peligro.
- `FREEZE_THAW_CONTEXT`: secuencia de temperatura compatible con rehielo; no diagnóstico de hielo en pista.
- `HIGH_WIND_FORECAST`: viento previsto y altitud/área de referencia de la fuente.
- `SOURCE_STALE` / `SOURCE_DOWN`: falta de actualización o fallo del proveedor.

No emitir avisos de avalancha, seguridad, apertura o condiciones de pista como decisión oficial.

## Identidad y deduplicación

Clave idempotente:
`SHA256(rule_id | resort_id | entity_id | event_type | source_id | valid_period | normalized_value | threshold_version)`.

Cada alerta debe guardar ID y clave idempotente, tipo, severidad y regla/version, valor anterior/nuevo y unidades, fuente, URL, fecha de publicación/observación, captura y periodo de validez, resort/sector/entidad, impacto no alarmista, estado NEW/ACKNOWLEDGED/RESOLVED/SUPPRESSED/DELIVERY_FAILED y estado de entrega.

No duplicar un evento por cada polling. Los cambios menores al umbral o causados por parser/versionado se suprimen y auditan.

## Reglas y umbrales

Los umbrales de espesor, viento y precipitación deben ser configurados por el responsable del piloto y documentados. No se fijan valores de seguridad por defecto. Los eventos de fuente caída se activan según la frecuencia contractual y tolerancia de retraso de cada fuente, no según un polling arbitrario.

## Canales

- Panel: pendiente de endpoint persistente de alertas y componente UI validado.
- Email: pendiente de proveedor SMTP/API, dominio remitente, SPF/DKIM/DMARC, secretos en servidor, destinatarios autorizados, prueba de rebote y política de reintentos. No hay proveedor configurado.
- SMS: fuera de alcance.

## Criterios PASS

1. Repetir la misma entrada 10 veces produce una sola alerta.
2. Un cambio real sobre umbral genera exactamente una alerta.
3. Un dato stale/no autorizado no genera alertas operativas de nieve/pista; puede generar SOURCE_STALE.
4. El fallo de email no pierde la alerta del panel ni crea duplicados.
5. Cada alerta permite abrir la fuente y reconstruir el dato de origen.
6. La prueba incluye ambas estaciones y una fuente caída.
