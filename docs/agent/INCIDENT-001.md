# INCIDENTE-001 — Inicialización lazy del esquema en producción

**Estado:** documentado; investigación de contenido pendiente.  
**Ventana auditada:** 2026-12-13 18:45:00–19:35:00 UTC.  
**Entorno:** Railway \`production\`, servicio \`NIEVE\`, proyecto \`tranquil-wholeness\`.

**Descripción requerida:** esquema creado por inicialización lazy fuera de la migración aprobada; tablas presentes; contenido no verificado.

## Evidencia de solo lectura

- Railway registró cuatro eventos \`persistence_auto_init_executed\`:
  - 18:52:39.517 UTC
  - 19:00:04.609 UTC
  - 19:01:13.102 UTC
  - 19:09:50.036 UTC
- En la misma ventana, las rutas \`/api/predictions/*\` acumularon 4 respuestas HTTP 200 y 6 HTTP 503.
- \`/api/alerts\` acumuló 3 respuestas HTTP 200, 4 respuestas HTTP 503 y 1 HTTP 499 (petición cancelada).
- El chequeo posterior al despliegue de \`469f8dc7c1e076c33e19d5e3cf215c66f2c4540a\` obtuvo:
  - \`GET /api/health\`: HTTP 200; \`persistence.state=ready\`, \`schema_ready=true\`, \`auto_init=true\`.
  - \`GET /health\`: HTTP 200, mismo payload.
  - \`GET /ready\`: HTTP 200; \`status=ready\`, \`missing_tables=[]\`, PostGIS \`3.7.0\`.
- El inventario de variables de Railway no contiene \`PERSISTENCE_AUTO_INIT\`; el valor efectivo continúa siendo el predeterminado \`true\`.

## Alcance y límites

No se consultaron contenidos de filas ni se realizó una auditoría de integridad de los datos históricos. No se ejecutó SQL de escritura durante esta investigación. No se atribuyen eventos a personas ni direcciones IP.

## Tratamiento

Mantener el incidente abierto hasta completar la reconciliación de esquema, la revisión de los datos existentes y el cierre de W4.2. La adopción/migración de producción queda separada y sujeta a K3, aprobación del revisor y controles G0.
