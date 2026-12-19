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
