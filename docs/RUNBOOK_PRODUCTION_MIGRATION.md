# Runbook de migración de producción — NIEVE

**Estado: PREPARADO, NO EJECUTADO.** La ejecución requiere autorización G0 válida, copia de seguridad restaurada y aprobación del propietario. Este documento no autoriza por sí mismo la migración.

## 1. Alcance y cambios

La migración versionada `001_weather_snapshot_persistence` crea, de forma aditiva e idempotente:

- `weather_snapshot`
- `weather_snapshot_hourly`
- `weather_snapshot_capture`
- índices asociados y `schema_migrations`

No altera las cinco tablas existentes (`resort`, `piste`, `forecast_run`, `piste_prediction`, `normalized_observation`) ni `spatial_ref_sys`. No contiene `DROP`, `TRUNCATE`, `DELETE` ni `ALTER ... DROP`.

## 2. Precondiciones obligatorias

1. G0 completo, vigente (máximo siete días) y modo APROBACION_1_CLIC.
2. Ventana de mantenimiento comunicada y propietario presente.
3. Obtener `DATABASE_URL_PROD` desde el secreto de GitHub Environment `production`. Nunca imprimirlo ni copiarlo al repo.
4. Confirmar la versión del servidor:
   ```bash
   psql "$DATABASE_URL_PROD" -XAt -c "SELECT version()"
   ```
5. Realizar backup custom y guardar el SHA-256 fuera del repositorio:
   ```bash
   pg_dump --format=custom --no-owner --no-acl --file=/secure/path/nieve-production.dump "$DATABASE_URL_PROD"
   sha256sum /secure/path/nieve-production.dump
   ```
   El cliente `pg_dump` debe tener la misma versión mayor que el servidor.
6. Restaurar el dump en una instancia aislada PostGIS compatible. Verificar los recuentos de las cinco tablas heredadas y `spatial_ref_sys`. No continuar si no coincide.
7. Ensayar `--dry-run`, `apply`, segunda ejecución y `--verify` sobre esa restauración. Comparar hash de esquema y recuentos de las cinco tablas antes y después.

## 3. Ensayo manual (solo en la restauración aislada)

Desde la raíz del repositorio:

```bash
DATABASE_URL="$DATABASE_URL_REHEARSAL" python backend/app/migrate.py --dry-run
MIGRATE_CONFIRM=I_HAVE_A_BACKUP DATABASE_URL="$DATABASE_URL_REHEARSAL" python backend/app/migrate.py apply
MIGRATE_CONFIRM=I_HAVE_A_BACKUP DATABASE_URL="$DATABASE_URL_REHEARSAL" python backend/app/migrate.py apply
DATABASE_URL="$DATABASE_URL_REHEARSAL" python backend/app/migrate.py --verify
```

La segunda ejecución debe ser idempotente. `--verify` debe devolver `ready`. La prueba de CI comprueba también la convergencia de un esquema con `weather_snapshot` ya creado.

## 4. Aplicación en producción

Solo después de la restauración y ensayo satisfactorios, y de la aprobación del Environment `production`:

```bash
DATABASE_URL="$DATABASE_URL_PROD" python backend/app/migrate.py --dry-run
MIGRATE_CONFIRM=I_HAVE_A_BACKUP DATABASE_URL="$DATABASE_URL_PROD" python backend/app/migrate.py apply
DATABASE_URL="$DATABASE_URL_PROD" python backend/app/migrate.py --verify
curl --fail --silent --show-error https://nieve-production.up.railway.app/ready
```

Criterio de éxito: `--verify` devuelve `ready`; `/ready` responde HTTP 200; las tres tablas meteorológicas e índices existen; los hashes de esquema y recuentos de las cinco tablas heredadas coinciden exactamente con los del backup restaurado. Registrar solo hashes, recuentos y estados, nunca filas ni DSN.

## 5. Cierre y flag de inicialización

Después de verificar producción, el propietario debe cambiar únicamente `PERSISTENCE_AUTO_INIT=false` en Railway para el servicio NIEVE / entorno production. No se debe cambiar ninguna otra variable, servicio, imagen ni configuración. Tras el nuevo deployment, comprobar `/health` (debe mostrar `persistence.auto_init=false`) y `/ready` (200).

La configuración de GitHub Environment `production` debe tener un revisor obligatorio configurado en Settings → Environments → production → Required reviewers. El workflow referencia el Environment, pero esa regla de protección no puede crearse desde el YAML.

## 6. Rollback y respuesta ante anomalías

- Antes del commit de la transacción, cualquier error provoca rollback transaccional.
- Después de aplicar DDL aditivo, no ejecutar `DROP`, restauración ni rollback destructivo en producción.
- Si cualquier recuento o hash heredado difiere, detener el procedimiento y preservar logs/hashes. No restaurar sobre producción.
- La recuperación se hace restaurando en una instancia nueva; la conmutación o sustitución de servicio la decide el propietario.
- No reintentar una migración con checksum distinto para una versión ya registrada. Crear una nueva versión de migración.

## 7. Tiempo

No medido en producción. La duración del backup y restauración depende del volumen; medirla en el ensayo. La aplicación del DDL es pequeña, pero no se promete un tiempo total antes de medir el ensayo.
