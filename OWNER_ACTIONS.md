# OWNER_ACTIONS — FORTRESS-COMPLETE
Fecha: 2026-12-19
Repositorio auditado: DrRomanSalvador/NIEVE
Estado general: PARCIAL — no es una certificación de seguridad total.
Gasto registrado: 0,00 €.

## Acciones manuales obligatorias

### 1. Backup Git completo — BLOCKED
La integración de GitHub utilizada por este agente no ofrece checkout/clone ni acceso a un shell Git autenticado. No se ha generado un `git bundle --all`.
Desde un equipo con Git y acceso al repositorio:
```bash
git clone --mirror https://github.com/DrRomanSalvador/NIEVE.git NIEVE.git
cd NIEVE.git
git bundle create ../nieve-backup.bundle --all
git bundle verify ../nieve-backup.bundle
sha256sum ../nieve-backup.bundle
```
Guarda bundle y SHA-256 fuera del repositorio, en almacenamiento cifrado con acceso restringido. No borres ni reescribas refs antes de verificar el bundle.

### 2. Accesos — BLOCKED
La integración no permite enumerar colaboradores, deploy keys, GitHub Apps instaladas ni tokens con escritura.
En GitHub: Settings → Collaborators and teams; Settings → Deploy keys; Settings → Applications → Installed GitHub Apps; Settings → Developer settings → Personal access tokens.
Exporta la lista de usuarios, claves, Apps y permisos. Identifica propietario, finalidad y última actividad. Revoca únicamente credenciales no reconocidas o innecesarias después de confirmar dependencias de CI/deploy. No compartas valores de tokens.

### 3. Secretos y rotación — PARTIAL
Railway production fue identificado: proyecto `tranquil-wholeness`, servicio `NIEVE`, además de servicios `Postgres` y `nieve-db-backup-20261217`. La conexión OAuth devuelve nombres de variables, no sus valores. Nombres sensibles que requieren revisión del propietario:
- NIEVE: `INGESTION_ADMIN_TOKEN`, `MIGRATE_CONFIRM`, `DATABASE_URL`.
- Postgres: `PGPASSWORD`, `POSTGRES_PASSWORD`.
- Backup: `POSTGRES_PASSWORD`, `SOURCE_DATABASE_URL`.
No se ha confirmado exposición ni se han rotado estos valores. No los copies a informes. Sigue el orden de rotación descrito abajo.
Se eliminó la allowlist de `.gitleaks.toml` que excluía placeholders de desarrollo. No se ha ejecutado Gitleaks sobre todas las ramas ni todo el historial.
Después del backup, ejecuta:
```bash
gitleaks detect --source . --log-opts="--all" --no-banner --redact
```
Revisa también los ficheros de configuración y variables de Actions/Railway. Si aparece una credencial real:
1. Identifica servicio consumidor y todos sus despliegues.
2. Crea una credencial nueva en el proveedor y actualiza primero el entorno de staging.
3. Verifica conectividad y despliegue.
4. Actualiza producción y reinicia/redeploy los consumidores.
5. Revoca la credencial antigua.
6. Repite el escaneo y documenta la revocación sin copiar el secreto al informe.
No se ha rotado ninguna credencial en esta auditoría.

### 4. Historial Git — BLOCKED
No se ha ejecutado `git-filter-repo`, no se ha reescrito el historial y no se ha hecho force-push. Tras identificar secretos confirmados y verificar backup:
```bash
git filter-repo --sensitive-data-removal --invert-paths --path <RUTA_CONFIRMADA>
gitleaks detect --source . --log-opts="--all" --no-banner --redact
git push --force --all
git push --force --tags
```
No uses el comando de purga sin sustituir la ruta por la ruta exacta confirmada y revisar los impactos en ramas, tags, forks y clones. Solicita a GitHub la eliminación de vistas cacheadas mediante soporte cuando proceda. Los secretos filtrados deben rotarse aunque se purgue el historial.

### 5. Ramas y protección — PARTIAL
GitHub devolvió 175 ramas; ninguna figura protegida. No se ha eliminado ninguna rama.
Después del backup, obtener para cada rama SHA, fecha y autor del último commit; clasificar mergeada/no mergeada y dependencias de despliegue. Proteger `main` en Settings → Rules → Rulesets:
- Require a pull request before merging.
- Require status checks to pass (seleccionar los checks obligatorios reales).
- Block force pushes.
- Restrict deletions.
- Restrict updates/pushes a la identidad propietaria y bots de CI estrictamente necesarios.
No eliminar ramas hasta revisar su contenido y dependencias.

### 6. Dependencias — BLOCKED
El agente no dispone de checkout local del repositorio; no ha ejecutado `npm audit`, ni generado SBOM ni inventario de licencias.
Con checkout:
```bash
npm ci
npm audit --json > npm-audit.json
npm audit
npx @cyclonedx/cyclonedx-npm --output-file SBOM.json
```
Conserva el lockfile. Corrige vulnerabilidades altas/críticas mediante cambios mínimos y CI. Revisa licencias de dependencias transitivas y genera `THIRD_PARTY_NOTICES.md`; no elimines paquetes sin verificar compatibilidad.

### 7. Build propietario — BLOCKED
No se ha generado un build nuevo, ni un ZIP actualizado, ni un tag `v1.0.0` en el repositorio de destino. El ZIP anterior es un artefacto histórico y no acredita el estado actual del código.
Antes de publicar: confirmar titular legal y alcance de derechos; generar minificado sin source maps; incluir LICENSE, NOTICE y THIRD_PARTY_NOTICES; probar extracción y ejecución con `file://`; verificar ausencia de peticiones HTTP(S); calcular SHA-256 y adjuntar el resultado a un tag/release.

### 8. Distribución — PARTIAL
El workflow `.github/workflows/mvp.yml` del repositorio antiguo se ha dejado sin triggers (`on: []`) para detener nuevas ejecuciones automáticas/manuales de la fábrica CSV Audit. Los artifacts ya existentes no se han borrado.
`csv-audit-private` está privado y vacío; la integración falló previamente al crear el primer commit. No se ha subido código ni ZIP a ese repositorio.
No distribuir ni vender desde NIEVE. Para habilitar el repositorio privado de destino, inicialízalo con un primer commit raíz mediante una operación Git Data API/CLI que soporte repositorios vacíos; después migrar únicamente archivos revisados, sin historial ni secretos.

### 9. Monitorización — BLOCKED
El proyecto Railway `tranquil-wholeness` / producción se ha identificado mediante el destino de estado de GitHub. No se han leído valores de variables: la conexión OAuth solo devuelve nombres. Hay un despliegue de Railway en cola para el commit de documentación de seguridad; el código de aplicación no se modificó. También hay un cambio staged anterior en el entorno de producción (dos entradas relacionadas con Postgres y `DATABASE_PUBLIC_URL`), que no se ha aplicado ni alterado.
No se han activado reglas de alertas ni Dependabot/GitHub secret scanning por falta de permisos administrativos expuestos en la integración.
En GitHub: Settings → Code security and analysis → activar Secret scanning y Push protection si están disponibles; activar Dependabot alerts y security updates. Configurar notificaciones al propietario. Revisar trimestralmente accesos, tokens, dependencias, ramas y reglas de protección.

### 10. Cierre
No declarar el repositorio “100% seguro”. La certificación solo podrá pasar a BLINDAJE VERIFICADO cuando exista backup comprobado, escaneo completo, control de accesos, protección de main, dependencias auditadas, build reproducible y monitorización activa.


## TOTAL-RECOVERY — instrucciones operativas verificables (2026-12-19)

### A. Git bundle: ejecutar fuera de la integración
La integración disponible no proporciona un shell Git autenticado ni un checkout local; por tanto, el agente no puede ejecutar ni certificar el bundle. En un equipo con Git instalado y autenticación GitHub:
```bash
git clone https://github.com/DrRomanSalvador/NIEVE.git NIEVE-recovery
cd NIEVE-recovery
git fetch --all --prune
git bundle create ../nieve-all.bundle --all
git bundle verify ../nieve-all.bundle
mkdir ../nieve-bundle-restore
git clone ../nieve-all.bundle ../nieve-bundle-restore
cd ../nieve-bundle-restore
git branch -a
git for-each-ref --format='%(refname:short)' refs/heads | wc -l
sha256sum ../nieve-all.bundle
```
Comprueba que el clon contiene `main` y compara la lista completa de refs con el inventario remoto tomado en la misma ventana. Guarda `nieve-all.bundle` y su SHA-256 en almacenamiento cifrado fuera del repositorio. El número histórico de 175 ramas debe revalidarse; no lo uses como única prueba de integridad. Si el conteo/lista no coincide, el backup no pasa.

### B. PostgreSQL: habilitar acceso temporal en ventana controlada
La auditoría Railway no encontró backups ni schedules en los volúmenes de NIEVE, Postgres y el servicio llamado backup. El servicio `nieve-db-backup-20261217` ejecuta `sleep infinity`; no es un proceso de backup. No hay evidencia de un dump PostgreSQL restaurable.
No aplicar el parche staged de producción existente. Para una extracción temporal, el propietario debe elegir una de estas vías en Railway → proyecto `tranquil-wholeness` → `production` → servicio `Postgres`:
1. Preferida si está disponible: habilitar TCP Proxy temporal para el puerto PostgreSQL 5432, anotar host/puerto y restringir el uso a la IP/equipo de recuperación. No compartir la URL ni contraseña por chat.
2. Alternativa: habilitar temporalmente `DATABASE_PUBLIC_URL` mediante el mecanismo oficial de Railway, con acceso limitado y credencial de mínimo privilegio.
3. Tras obtener conectividad desde un equipo controlado, ejecutar:
```bash
umask 077
pg_dump --format=custom --no-owner --no-acl "$DATABASE_URL" --file=nieve-$(date -u +%Y%m%dT%H%M%SZ).dump
pg_restore --list nieve-*.dump > dump-contents.txt
sha256sum nieve-*.dump
```
4. Restaurar el dump en una instancia PostgreSQL aislada y vacía, nunca sobre producción:
```bash
createdb nieve_restore_test
pg_restore --exit-on-error --no-owner --no-acl --dbname=nieve_restore_test nieve-<timestamp>.dump
```
5. Comparar inventario de esquemas/tablas y recuentos de filas de las tablas críticas entre origen y restauración; guardar salida sin datos personales. Solo entonces declarar backup restaurable.
6. Revocar/deshabilitar el acceso público temporal y eliminar el proxy una vez completada la extracción, después de comprobar que no queda ninguna dependencia operativa.

### C. Puertas bloqueadas
No ejecutar Gitleaks global, git-filter-repo, force-push, rotación, borrado de ramas, publicación de ZIP/release ni migración de CSV Audit hasta que A y B hayan pasado y exista restauración probada. El commit de este documento no equivale a backup ni a purga de historial.


---

# ZERO-COST-CLOSE — GitHub Actions runbook (2026-12-19)

Budget ceiling: EUR 0.00. Do not enable paid plans, overages, paid runners or external services.

The isolated branch `security/zero-cost-close-20261219` adds manual-only workflows:
- `.github/workflows/backup-git.yml`: full-history checkout, all refs/tags fetch, bundle creation, bundle verify, mirror clone, fsck, branch count expected 175, SHA-256 and artifact.
- `.github/workflows/backup-db.yml`: reads Actions secret `DATABASE_URL`, runs custom-format pg_dump and restores to an isolated PostgreSQL 16 Actions service. If the secret is absent, it records BLOCKED without connecting.
- `.github/workflows/gitleaks-full.yml`: full-history Gitleaks scan with redacted report and no allowlist.
- `.github/workflows/dependency-sbom.yml`: npm/pip audit attempts and SBOM generation; no automatic dependency upgrades.

**These are definitions only. They have not run. No artifact or backup is certified.** Actions execution must remain within included free quota; stop if GitHub indicates any charge.

## Add DATABASE_URL secret (owner action)
GitHub repository → Settings → Secrets and variables → Actions → New repository secret.
Name exactly `DATABASE_URL`; value is the existing private Railway Postgres connection URL copied directly from Railway. Never paste it into chat, issues, commits or logs. This workflow reads the source only and restores into an isolated Actions service. Do not change Railway settings or variables.

## Run order
Run `backup-git.yml` manually first. Inspect the artifact: bundle exists; verify and mirror clone pass; fsck passes; branch count matches 175; SHA256 is recorded. Then run DB workflow and require a successful restore log and dump artifact. Then inspect redacted Gitleaks findings and dependency SBOM/audit outputs. Classify secrets as real/test/false positive without reproducing values.

## Protection and access
Keep the repository private; do not upgrade. Current plan does not offer free rulesets for this private repo. When available, protect main with PR required, approvals, required actual CI checks, conversation resolution, no force pushes/deletion, include administrators, and restrict pushes to minimum maintainers. Current connected API cannot fully enumerate collaborators, deploy keys, app permissions and PATs. Owner must review Settings → Collaborators and teams, Deploy keys, GitHub Apps, Actions secrets and personal access tokens; remove only confirmed unnecessary identities after dependency review.

Do not delete branches, rewrite history, rotate secrets, alter Railway, or distribute a proprietary ZIP/tag until verified backups and dependency/licensing review are complete.

## Execution blocker — workflows are not yet on default branch

GitHub requires a `workflow_dispatch` workflow to exist on the default branch before it can be manually dispatched. These workflow definitions currently exist only on `security/zero-cost-close-20261219`. They have intentionally not been merged or made push-triggered: merging into `main` could trigger the Railway production deployment, and push-triggering would start Actions runs without a verified free-quota balance. No production-impacting step or potentially billable run has been initiated.

Therefore, do not follow the manual Run workflow steps yet. First, owner must arrange a safe integration window that prevents an unintended Railway deployment and confirms GitHub Actions free allowance / zero overage. Until then all artifacts remain NOT GENERATED.