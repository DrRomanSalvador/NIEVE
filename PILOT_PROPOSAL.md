# Propuesta de piloto LIVE-ARAMON — Formigal y Panticosa

**Estado comercial:** BLOQUEADO / PREOFERTA CONDICIONADA.  
**Duración objetivo:** 8 semanas, desde que estén habilitados datos, responsables, licencias y aceptación de seguridad.  
**Ámbito objetivo:** Formigal y Panticosa.  
**Precio objetivo interno:** 12.500 € + IVA si procede. **No es una oferta comercial emitida ni un precio actualmente defendible**: no debe cotizarse ni facturarse hasta superar las puertas de fuentes, producto, alertas, calidad y legal.

## Resultado que se pretende entregar

Una vista única de operaciones para dos estaciones que reúna, con procedencia visible:
- Parte oficial y estados de pistas/remontes, solo tras permiso de reutilización comercial.
- Enlaces a webcams oficiales; imágenes no se copian ni incrustan sin licencia.
- Nieve observada y espesor solo cuando la fuente lo mida y la licencia lo permita.
- Meteorología y previsión diaria/horaria con fuente, ciclo, fecha y cobertura.
- Historial operativo y meteorológico de siete días cuando la persistencia append-only esté habilitada.
- Alertas deduplicadas en panel y email tras configurar y validar el canal.
- Exportación CSV/PDF con procedencia, cobertura y limitaciones.

## Trabajo de 8 semanas

1. **Semana 1 — fuentes y derechos:** autorización Aramón; API keys AEMET si necesarias; lista de fuentes aprobadas; responsables y roles.
2. **Semana 2 — conectores:** AEMET y ECMWF con datos comerciales reutilizables; Aramón solo por endpoint autorizado; ingestión con hash, frecuencia, fallback y QC.
3. **Semana 3 — modelo/histórico:** estados de pistas/remontes, meteorología, nieve, ejecuciones de ingesta y cambios append-only; backup y restore ensayados.
4. **Semana 4 — dashboard:** dos estaciones, sectores, cobertura, frescura y estado vacío; enlaces oficiales.
5. **Semana 5 — alertas:** reglas acordadas, deduplicación, email, reintentos, ACK/resolución.
6. **Semana 6 — exportación:** CSV/PDF probados con trazabilidad.
7. **Semana 7 — validación:** 10 comparaciones con parte oficial, latencia, cobertura, discrepancias y fallos/fallback.
8. **Semana 8 — aceptación:** revisión conjunta, documentación, formación y entrega.

## Condiciones previas

- Permiso escrito de Aramón para reutilizar/almacenar el parte, estados de pistas/remontes y cualquier inventario/cartografía que se integre.
- Datos históricos del operador con timestamps, unidades, identificadores, QC y derechos de uso.
- Confirmación del responsable de estación y técnico de datos.
- Acceso a secretos del proveedor por canal seguro; nunca en Git ni frontend.
- Backup privado y restauración probada antes de cualquier migración de producción.
- Proveedor de email y dominio de envío configurados; si no existe opción gratuita y adecuada, se cotiza aparte y no se activa con gasto cero.

## Exclusiones y límites

No es un sistema oficial de apertura, seguridad, avalanchas ni prevención de accidentes. No garantiza exactitud ni disponibilidad. La predicción física de nieve sigue experimental y no calibrada para el dominio local. El dashboard no inventa datos ausentes. La fase actual no acredita SLA ni uso comercial de contenidos Aramón.

## Puertas de aceptación

La oferta de 12.500 € solo se emite si fuentes, licencias, ingesta, dashboard, alertas deduplicadas, exportación, validación, seguridad y legal están en PASS. A fecha de este documento hay puertas BLOCKED/PARTIAL; por ello el precio es únicamente objetivo interno.
