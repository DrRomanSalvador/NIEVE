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
