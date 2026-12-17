# INCIDENTE-001 — Inicialización lazy del esquema en producción

**Estado:** documentado; investigación de contenido pendiente.  
**Ventana auditada:** 2026-12-13 18:45:00–19:35:00 UTC.  
**Entorno:** Railway `production`, servicio `NIEVE`, proyecto `tranquil-wholeness`.

**Descripción:** esquema creado por inicialización lazy fuera de la migración aprobada; tablas presentes; contenido no verificado.

## Evidencia de solo lectura

- Railway registró cuatro eventos `persistence_auto_init_executed`:
  - 18:52:39.517 UTC
  - 19:00:04.609 UTC
  - 19:01:13.102 UTC
  - 19:09:50.036 UTC
- En la misma ventana, `/api/predictions/*` acumuló 4 respuestas HTTP 200 y 6 HTTP 503.
- `/api/alerts` acumuló 3 respuestas HTTP 200, 4 respuestas HTTP 503 y 1 HTTP 499 (petición cancelada).
- CI #505 ejecutó GETs de solo lectura a las rutas de salud a las 19:41:40 UTC, antes de que el deployment `82830110` alcanzara SUCCESS a las 19:42:03 UTC. Esos GETs son evidencia predeployment, no una verificación posterior.
- Tras el deployment `edd1fcce-33d5-4c25-bf2b-181e4d71f43e` sobre SHA `964253d0b695bb4cb370a41271006b600f02985f` (SUCCESS a las 19:56:10 UTC), CI #527 realizó GETs de producción a las 19:57:31 UTC:
  - `GET /api/health`: HTTP 200; `persistence.state=ready`, `mode=ready`, `schema_ready=true`, `auto_init=true`, `readiness.status=ready`, `missing_tables=[]`, PostGIS `3.7.0`.
  - `GET /health`: HTTP 200, mismo payload.
  - `GET /ready`: HTTP 200; `status=ready`, `missing_tables=[]`, PostGIS `3.7.0`.
- El inventario de variables de Railway no contiene `PERSISTENCE_AUTO_INIT`; el valor efectivo continúa siendo el predeterminado `true`.

## Alcance y límites

No se consultaron contenidos de filas ni se realizó una auditoría de integridad de los datos históricos. No se ejecutó SQL de escritura durante esta investigación. No se atribuyen eventos a personas ni direcciones IP.

## Tratamiento

Mantener el incidente abierto hasta completar la reconciliación de esquema, la revisión de los datos existentes y el cierre de W4.2. La adopción/migración de producción queda separada y sujeta a K3, aprobación del revisor y controles G0.


## Verificación posterior del código — 14 diciembre 2026

- [VERIFICADO] En main `31de15e0a238146341da359701b78c1def15b0e6`, `backend/app/db.py` establece `PERSISTENCE_AUTO_INIT=false` como valor por defecto. El flujo Compose también declara `false`.
- [AUSENTE / NO VERIFICADO] No se ha podido confirmar el valor efectivo de la variable en el proceso Railway actual: la lectura de variables/deployment no resolvió el recurso de servicio. No se debe inferir el runtime a partir del default del repositorio.
- [VERIFICADO] Los cuatro eventos lazy-init y las respuestas HTTP de la ventana auditada pertenecen al 13 de diciembre. Se conservan como evidencia histórica, no como prueba de que el runtime actual siga usando `true`.
- [AUSENTE / NO VERIFICADO] El contenido e integridad de las filas históricas de producción siguen sin inspeccionarse. No se ha ejecutado SQL contra la base de producción ni se han realizado escrituras.
- Tratamiento: mantener el incidente abierto hasta que una revisión de solo lectura autorizada pueda confirmar el estado actual y un proceso de reconciliación de datos autorizado determine el contenido histórico. Esta documentación no autoriza cambios de Railway ni migraciones.

## Estado de plataforma — 14 diciembre 2026

- [VERIFICADO] Railway reportó el deployment `51bf1b55-7a2c-44e7-bf4d-8d398137fa0f` como SUCCESS para el commit `ec1071f5f60f813cca462bff706ba688295ae0c3`.
- [VERIFICADO] El inventario de entorno reportó NIEVE y Postgres ONLINE, 1/1 réplica cada uno, sin warnings, críticos ni fallos recientes.
- [AUSENTE / NO VERIFICADO] No se obtuvo una respuesta HTTP posterior al deployment de `GET /ready` ni de `GET /api/health`; estado ONLINE de Railway no sustituye esas sondas.
- [AUSENTE / NO VERIFICADO] El valor efectivo de `PERSISTENCE_AUTO_INIT` en el proceso desplegado no se ha leído. El código mantiene `false` como valor por defecto.
- [AUSENTE / NO VERIFICADO] El contenido e integridad de las filas históricas no se han inspeccionado en esta actualización.

El incidente permanece documentado como histórico y abierto para reconciliación de contenido. Esta actualización no afirma que exista un fallo activo en el servicio ni que las filas históricas sean incorrectas.
