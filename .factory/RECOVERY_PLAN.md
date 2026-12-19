# NIEVE / CSV Audit — Recovery Plan

Fecha de auditoría: 2026-12-19
Principio: recuperar antes de limpiar; no realizar operaciones destructivas sin backup verificable y restauración probada.

## Estado de congelación
- Repositorio: `DrRomanSalvador/NIEVE` (privado).
- Rama principal: `main`; último commit observado tras los cambios documentales de recuperación: `4ac479af6f2a8b7e46cad8498608f72eac18efb5` (confirmado mediante búsqueda de commits, 2026-12-19).
- Ramas observadas: 175; ninguna protegida en la última enumeración.
- Railway: proyecto `tranquil-wholeness`, entorno `production` (sfo).
- Servicios: NIEVE (live), Postgres (live-with-staged-changes), nieve-db-backup-20261217 (live, contenedor inactivo con startCommand `sleep infinity`); bucket `nieve-ecmwf-archive`.
- Backups Railway consultados: sin backups ni schedules para los volúmenes de los tres servicios.
- Cambios destructivos: congelados. No se han borrado ramas, reescrito refs ni rotado secretos.

## Ocho puertas
| Puerta | Estado | Evidencia / bloqueo |
|---|---|---|
| 1. Backup Git verificable | BLOCKED | No hay checkout Git local ni bundle generado. La API de GitHub no sustituye `git bundle --all`, `verify` y clon de prueba. |
| 2. Backup PostgreSQL restaurable | BLOCKED | Railway no lista backups/schedules. No se ha ejecutado `pg_dump`, `pg_restore --list` ni restauración aislada. |
| 3. Secretos e historial | BLOCKED | No se ha ejecutado Gitleaks sobre todos los refs/historial. No rotar ni purgar hasta clasificar hallazgos y asegurar backups. |
| 4. Ramas y protección | PARTIAL | 175 ramas observadas; ninguna protegida. No se ha auditado autor/último commit de todas ni aplicado ruleset. |
| 5. Accesos | BLOCKED | No hay inventario completo verificable de colaboradores, deploy keys, GitHub Apps y tokens de escritura. |
| 6. Dependencias y build | BLOCKED | No hay checkout para npm audit, SBOM, notices, build reproducible, ZIP offline ni SHA verificado en esta ejecución. |
| 7. Distribución y monitorización | BLOCKED | No se ha verificado release/artefacto privado ni alertas efectivas; repositorio oficial CSV Audit no está confirmado como fuente única. |
| 8. Certificación | PARTIAL | Certificación global no superada. No declarar PASS sin evidencia primaria reproducible. |

## Restricciones de ejecución
- Gasto autorizado: 0,00 €; no habilitar planes ni recursos de pago.
- No aplicar el parche staged de Railway (incluye proxy TCP y DATABASE_PUBLIC_URL) sin ventana controlada y aprobación operativa específica.
- No exponer valores de variables/credenciales en informes.
- CSV Audit no se distribuye ni se declara vendible hasta completar controles de seguridad, privacidad, licencias y restauración.
