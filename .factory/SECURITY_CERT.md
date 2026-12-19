# TOTAL-RECOVERY — SECURITY CERT

Fecha de corte: 2026-12-19
Repositorio: DrRomanSalvador/NIEVE (privado)
Gasto registrado: 0,00 €.
Estado: PARCIAL. No constituye certificación de seguridad completa.

| Puerta | Estado | Evidencia | Bloqueo |
|---|---|---|---|
| 1. Backup Git verificable | BLOCKED | No existe bundle creado, verificado y restaurado en esta ejecución. | La integración no proporciona shell Git autenticado ni checkout. Consultar OWNER_ACTIONS.md para ejecutar bundle, verify, clon y SHA-256. |
| 2. Backup PostgreSQL restaurable | BLOCKED | Railway devolvió backups=[] y schedules=[] para NIEVE, Postgres y nieve-db-backup-20261217. | No hay dump probado ni restauración aislada. El servicio llamado backup ejecuta sleep infinity. Se requiere acceso temporal controlado a PostgreSQL y restauración de prueba. |
| 3. Secretos e historial | BLOCKED | .gitleaks.toml no contiene allowlist de exclusión. | No se ejecutó Gitleaks en todos los refs/historial. No hay clasificación de hallazgos, rotación ni purga. |
| 4. Ramas y protección | PARTIAL | Inventario previo: 175 ramas; ninguna protegida, incluida main. | No se obtuvo inventario completo de último commit/autor de cada rama ni se aplicó ruleset. No se eliminó ninguna rama. |
| 5. Accesos | BLOCKED | No hay inventario completo verificable de colaboradores, deploy keys, GitHub Apps y tokens con escritura. | La integración no expone todos los endpoints administrativos requeridos. OWNER_ACTIONS.md indica las pantallas exactas para inventario/revocación. |
| 6. Dependencias y build | BLOCKED | No hay npm audit, SBOM, notices, build minificado ni ZIP reconstruido desde un checkout de esta ejecución. | Sin checkout local no se pueden ejecutar ni verificar esos artefactos. No se creó tag v1.0.0. |
| 7. Distribución y monitorización | BLOCKED | csv-audit-private fue previamente observado privado y vacío; workflow de distribución en NIEVE estaba congelado con on: []. | No hay ZIP/release privada verificada, escaneo de datos personales, alertas activas ni revisión trimestral configurada. |
| 8. Certificación | PARTIAL | .factory/RECOVERY_PLAN.md creado; OWNER_ACTIONS.md actualizado con instrucciones Git y PostgreSQL. | Las puertas 1–3 y 5–7 siguen bloqueadas. No se puede declarar BLINDAJE VERIFICADO. |

## Cambios realizados en esta ejecución
- Creado `.factory/RECOVERY_PLAN.md` (commit inicial: `3af73e4fd2b289d53feea5b589b3571df0eb390f`).
- Actualizado `OWNER_ACTIONS.md` con los comandos exactos de bundle Git y extracción/restauración PostgreSQL aislada (commit: `9a54ac1f97f7d826c2ed093b837eda174c1f4e3d`).
- No se borraron ramas, no se reescribió historial, no se rotaron credenciales, no se aplicó el patch staged de Railway, no se alteraron variables de producción y no se publicó un ZIP/release.

## Evidencia solicitada y estado
- Bundle Git + verify + clon + SHA-256: AUSENTE.
- Dump PostgreSQL + pg_restore --list + restore aislado + SHA-256: AUSENTE.
- Gitleaks historial completo: AUSENTE.
- SBOM.json: AUSENTE.
- ZIP offline probado con file:// y cero peticiones HTTP(S): AUSENTE.
- SHA de ZIP nuevo: AUSENTE.

No se declara PASS para ninguna puerta que requiera pruebas no ejecutadas. El gasto de esta ejecución es 0,00 €.


---

## ZERO-COST-CLOSE update — 2026-12-19

State remains **PARTIAL / BLOCKED — NOT CERTIFIED**. Budget EUR 0.00. Production untouched.

| Gate | State | Evidence | Blocker |
|---|---|---|---|
| Git bundle | BLOCKED | Manual workflow added on isolated branch `security/zero-cost-close-20261219`. | Not run; no artifact, bundle verification, mirror clone, fsck or SHA output. |
| PostgreSQL backup/restore | BLOCKED | Manual workflow with isolated PostgreSQL 16 target added. | Requires owner-created Actions secret `DATABASE_URL`; no dump or restore yet. |
| Gitleaks full history | BLOCKED | Manual full-history scan workflow added; report redaction enabled, no allowlist. | Not run; no report artifact or finding classification. |
| Dependency audit/SBOM | PARTIAL | Manual npm/pip audit and SBOM workflow added. | Not run; lockfile/license coverage and GPL/AGPL classification not verified. |
| Main protection | BLOCKED | Earlier live API enumeration: 175 branches, 0 protected, main unprotected. | Free rulesets unavailable for private repo on current plan; no plan or visibility changes allowed. |
| Access review | BLOCKED | Connected integration does not expose complete collaborator/deploy-key/PAT inventory. | Owner must review GitHub settings manually. |
| Proprietary distribution | BLOCKED | No license, ZIP or v1.0.0 tag created. | Ownership, existing license and third-party notices not cleared. |
| Production non-interference | PASS (scope-limited) | No Railway deployment, DB, variable, proxy or staged change touched. | Not a security certification. |

All workflows are manual-only. Workflow files are not evidence of execution. No global PASS until Git bundle and PostgreSQL restore artifacts are verified and main has enforceable protection.

## Execution constraint

All four workflows are currently present only on isolated branch `security/zero-cost-close-20261219`. GitHub manual dispatch requires the workflow on the default branch. They were not merged or push-triggered because merging to `main` could trigger Railway production deployment, and Actions free quota/overage state was not verified. Thus no Git bundle, DB dump/restore, Gitleaks report or SBOM artifact has been generated. No production change and no Actions run were initiated.