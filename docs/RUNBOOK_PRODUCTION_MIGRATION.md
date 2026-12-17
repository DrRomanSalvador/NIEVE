# Runbook de migración PostgreSQL de producción

**Estado al 17-12-2026: BLOQUEADO; NO EJECUTADO.** La base de producción conserva las tablas operativas y las capturas meteorológicas, pero falta el esquema NWP: `nwp_forecast_run` y `nwp_forecast_value`. El endpoint de ingesta informa `NWP_SCHEMA_MISSING`; por ello, los GRIB descargados por ECMWF no se persisten.

## 1. Evidencia y estado actual

- PostgreSQL 18 / PostGIS 3.7.0; volumen de 500 MB.
- `PERSISTENCE_AUTO_INIT=false`; no se permite que el arranque de la aplicación modifique el esquema. PR #137 está fusionada y desplegada en SHA `e63bca2`: `continuous_store._ensure_schema()` solo comprueba la existencia de la tabla y no ejecuta DDL. La auditoría estática cubre los 43 módulos `backend/app`; el único DDL de inicialización restante está en `db.py` y queda protegido por `PERSISTENCE_AUTO_INIT=true`. El runner explícito `migrate.py` sigue siendo el único mecanismo de migración.
- `weather_snapshot`, `weather_snapshot_hourly`, `weather_snapshot_capture` y `continuous_feed_snapshots` existen en producción.
- `nwp_forecast_run` y `nwp_forecast_value` faltan. La migración que los crea es `database/migrations/20261215_001_nwp_forecasts.sql`.
- Railway no devuelve backups ni schedules; PITR está deshabilitado. La operación de backup manual del servicio no está disponible en el plan/cuenta actual.
- El cambio staged que crearía un proxy TCP público y `DATABASE_PUBLIC_URL` no se ha aplicado. No se debe aplicar: el propietario no autorizó exponer PostgreSQL por TCP público ni contratar un runner temporal con coste.
- El runner corregido está desplegado en SHA `e63bca2`; descubre `0001_...`, `20261215_001_...` y `20261217_001_...`. `verify_schema` exige las tablas NWP y `continuous_feed_snapshots`. No aplicar migraciones en producción hasta completar backup privado y restore aislado.

No se ejecutó SQL de producción ni se inspeccionaron filas históricas para este diagnóstico.

## 2. Precondiciones obligatorias

1. Tener un método de backup privado y autorizado que conecte a PostgreSQL sin publicar un proxy TCP.
2. Crear un `pg_dump --format=custom` con cliente de la misma versión mayor que el servidor (PostgreSQL 18).
3. Calcular SHA-256 del dump y conservarlo fuera del repositorio y de artefactos públicos de CI.
4. Restaurar en una instancia PostGIS 3.7 aislada.
5. Comparar exactamente los recuentos de `resort`, `piste`, `forecast_run`, `piste_prediction` y `normalized_observation`; comprobar también la versión de PostGIS.
6. Ejecutar `--dry-run`, `apply` dos veces y `--verify` exclusivamente en la instancia aislada.
7. Confirmar que el runner corregido incluye `0001_weather_snapshot_tables.sql`, `20261215_001_nwp_forecasts.sql` y `20261217_001_continuous_feed_snapshots.sql`.

Si no se puede completar cualquiera de estos pasos, detenerse. Nunca restaurar un dump sobre el volumen de producción.

## 3. Backup y restore aislado

El workflow `.github/workflows/production-migrate.yml` usa actualmente `DATABASE_URL_PROD` desde GitHub Actions y presupone conectividad TCP desde el runner. Esa vía requiere un endpoint accesible desde fuera y no está autorizada en el estado actual.

No crear un proxy público ni desplegar un servicio temporal facturable para eludir este bloqueo. El procedimiento solo puede continuar cuando exista una vía privada aprobada que cumpla el mismo control de backup, SHA, restore PostGIS y comparación de recuentos. Las credenciales nunca se comparten por chat.

## 4. Aplicación de migraciones

La migración NWP es aditiva y crea dos tablas y sus índices. La migración de snapshots continuos crea `continuous_feed_snapshots`. No ejecutar `python -m app.migrate apply` en producción mientras se cumpla cualquiera de estas condiciones:

- no existe backup privado y restore aislado verificado;
- PR #137 no está fusionada con CI exacta en verde;
- el workflow no valida G0 correctamente;
- no está disponible la aprobación obligatoria del environment `production`.

La autorización G0 vigente registrada por el propietario es: propietario `Román Iglesias Salvador`, fecha `2026-12-13`, caducidad `2026-12-20`, modo `APROBACION_1_CLIC`, estaciones FORMIGAL y PANTICOSA (una estación por ejecución). El workflow compara literalmente con `ROMAN IGLESIAS SALVADOR`; para esta autorización exacta se debe introducir ese valor en `g0_owner` (forma ASCII en mayúsculas y sin tilde de `Román Iglesias Salvador`). No cambia la identidad, fecha ni aprobación. La ejecución sigue bloqueada por la falta de backup privado y por `DATABASE_URL_PROD` accesible desde GitHub Actions; no activar el proxy TCP público.

## 5. Verificación tras una futura migración

Solo después de la aplicación aprobada:

- `python -m app.migrate --verify` debe devolver `status=ready`.
- Deben existir todas las tablas y columnas de `REQUIRED_COLUMNS`, incluidos `nwp_forecast_run` y `nwp_forecast_value`.
- `GET /ready` debe devolver HTTP 200 y `status=ready`.
- Los recuentos de las cinco tablas heredadas deben permanecer idénticos al backup.
- La ingesta ECMWF debe pasar de `DEGRADED / NWP_SCHEMA_MISSING` a persistencia verificada; una descarga GRIB por sí sola no acredita persistencia.

## 6. Rollback y respuesta ante anomalías

La migración es aditiva. No ejecutar `DROP`, `TRUNCATE`, `DELETE` ni restaurar sobre producción. Si el backup, restore, comparación, migración o readiness falla, detenerse, conservar los logs y no intentar una reparación automática. La restauración siempre se ensaya en una instancia nueva; la conmutación la decide el propietario.
