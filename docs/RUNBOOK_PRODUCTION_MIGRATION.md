# Runbook de migración PostgreSQL de producción

**Estado: PREPARADO, NO EJECUTADO.** La migración añade tres tablas meteorológicas y schema_migrations. No modifica las cinco tablas de aplicación existentes. No debe ejecutarse hasta completar autorización, backup y restauración verificada.

## 1. Precondiciones obligatorias

1. Confirmar que el servicio Postgres de Railway es el destino correcto y que DATABASE_URL_PROD usa el proxy TCP público de ese servicio.
2. Crear una copia de seguridad consistente en formato custom y calcular SHA-256.
3. Restaurar esa copia en una instancia aislada y comprobar que la restauración termina sin errores.
4. Comparar los recuentos de resort, piste, forecast_run, piste_prediction y normalized_observation entre producción y la restauración.
5. Confirmar PostGIS instalado en la instancia restaurada.
6. Ejecutar --dry-run, apply, una segunda ejecución y --verify en la instancia aislada.
7. No continuar si falta una tabla previa, hay discrepancias de recuentos, la restauración no es íntegra o --verify no termina en ready.

La copia de seguridad debe permanecer fuera del repositorio y de los artefactos públicos de CI. No se debe compartir el dump como artefacto de GitHub Actions.

## 2. Backup manual equivalente

En un equipo con Docker y acceso autorizado al proxy TCP:

~~~bash
export DATABASE_URL_PROD='postgresql://...'
mkdir -p "$HOME/nieve-backups"
docker run --rm --network host \
  -v "$HOME/nieve-backups:/backup" postgres:18 \
  pg_dump --format=custom --no-owner --no-acl \
  --file=/backup/nieve-pre-migration.dump "$DATABASE_URL_PROD"
sha256sum "$HOME/nieve-backups/nieve-pre-migration.dump"
docker run --rm --network host \
  -v "$HOME/nieve-backups:/backup" postgres:18 \
  pg_restore --list /backup/nieve-pre-migration.dump
~~~

La imagen cliente debe coincidir con la versión mayor devuelta por SELECT version() o SHOW server_version_num. El ejemplo postgres:18 solo es válido si el servidor es PostgreSQL 18; el workflow comprueba el major antes de descargar el cliente exacto.

## 3. Ensayo aislado

Configurar DATABASE_URL para apuntar exclusivamente a la restauración aislada:

~~~bash
cd backend
python -m app.migrate --dry-run
MIGRATE_CONFIRM=I_HAVE_A_BACKUP python -m app.migrate apply
MIGRATE_CONFIRM=I_HAVE_A_BACKUP python -m app.migrate apply
python -m app.migrate --verify
~~~

Criterio de éxito:
- --verify devuelve status=ready.
- Existen weather_snapshot, weather_snapshot_hourly, weather_snapshot_capture y schema_migrations.
- Los cinco recuentos de tablas previas coinciden con el backup.
- La segunda ejecución no cambia esquema ni recuentos.
- Si falta una de las tres tablas nuevas, una nueva ejecución vuelve a crearla de forma idempotente.
- No hay DROP, TRUNCATE, DELETE ni ALTER ... DROP.

## 4. Ejecución mediante GitHub Actions

Workflow: .github/workflows/production-migrate.yml.

GitHub Environments requeridos:
- production-readonly: secreto DATABASE_URL_PROD, sin permisos de escritura ni cambios de configuración. Se usa solo para backup y ensayo.
- production: secreto DATABASE_URL_PROD y revisor obligatorio. La aprobación de este environment es la puerta previa a la migración real.

El secreto se duplica deliberadamente en ambos environments porque GitHub solo expone los secretos de un environment a los jobs que lo declaran. El dump permanece en el runner del job de backup/restauración; nunca se publica ni se pasa como artefacto. El job de producción recibe únicamente hash, versión mayor y recuentos.

El formulario del workflow valida G0 antes de leer el secreto. Cada ejecución exige una estación individual (FORMIGAL o PANTICOSA), propietario, fechas y modo sin corchetes. La autorización actual no supera esa validación y el workflow no debe ejecutarse todavía.

## 5. Verificación tras migrar

En producción, solo después de que el job termine:

~~~bash
curl --fail --silent --show-error https://nieve-production.up.railway.app/ready
~~~

Debe devolver HTTP 200 y status=ready.

Comprobar también los cinco recuentos de tablas previas. Deben coincidir exactamente con los valores obtenidos en el backup. El job publica solo recuentos, hash y estados; nunca filas ni cadenas de conexión.

## 6. Poner fin a la inicialización lazy

Solo después de verificar /ready=ready y los recuentos:

~~~bash
railway variable set PERSISTENCE_AUTO_INIT=false \
  --project tranquil-wholeness \
  --environment production \
  --service NIEVE
~~~

Esta orden cambia únicamente PERSISTENCE_AUTO_INIT. Después, confirmar por GET:
- /health: persistence.auto_init=false.
- /ready: HTTP 200 y status=ready.

Este cambio de Railway no forma parte del workflow actual ni se ha ejecutado.

## 7. Rollback y respuesta ante anomalías

La migración es aditiva. No hay rollback destructivo ni se debe restaurar el dump sobre producción.

- Si el backup, restore, ensayo o comparación falla: el workflow se detiene antes de producción.
- Si la migración de producción falla: detenerse; no ejecutar DROP, TRUNCATE, DELETE ni restaurar sobre el volumen de producción.
- Si cambia un recuento de una tabla previa: detenerse y reportar la discrepancia. No intentar repararla automáticamente.
- Si /ready no devuelve ready: mantener el estado, conservar logs y solicitar diagnóstico. La restauración se hace sobre una instancia nueva; la conmutación la decide el propietario.

## 8. Tiempo estimado

**[MODELADO]** La aplicación de tres tablas vacías e índices debería durar segundos o pocos minutos. El backup y la restauración dependen del volumen real, ancho de banda y carga; no se estima sin medir el dump. El workflow registra tiempos reales en cada ejecución.
