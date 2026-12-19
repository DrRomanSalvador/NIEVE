# FORTRESS-COMPLETE — SECURITY CERT
Fecha de corte: 2026-12-19
Repositorio: DrRomanSalvador/NIEVE
Commit de referencia al iniciar auditoría: 83449d752016fd8f53b09c2d9f02500c4f8eab0d
Commits de cambios de contención: 67ef92519a0cd4597cc6e262ce3fcc863ddfec8e; 9d07f8129c794cce23656ccc5e687e211f57f195
Gasto: 0,00 €.

**STATUS: PARCIAL.** No se certifica seguridad total.

| Puerta | Estado | Evidencia | Bloqueo |
|---|---|---|---|
| 1. Backup | BLOCKED | No existe bundle verificado en esta sesión. | GitHub connector no proporciona clone/checkout ni shell Git autenticado. |
| 2. Perímetro | PARTIAL | NIEVE privado; workflow mvp.yml actualizado a `on: []`. | Artefacts históricos permanecen; no se ha bloqueado toda posible distribución fuera de este workflow. |
| 3. Accesos | BLOCKED | API de repositorio consultada; endpoints de colaboradores y deploy keys no accesibles. | No se pueden enumerar ni verificar colaboradores, keys, Apps o tokens. |
| 4. Secretos | PARTIAL | Allowlist de .gitleaks.toml eliminada. No se muestran valores secretos en este informe. | No hay ejecución Gitleaks completa de árbol, ramas e historial; no se han rotado credenciales. |
| 5. Historial | BLOCKED | No se ha ejecutado git-filter-repo ni force-push. | Requiere bundle previo, escaneo completo y acceso Git local. |
| 6. Ramas | PARTIAL | 175 ramas listadas; GitHub indica protected=false en las 175, incluida main. | No se ha obtenido fecha/autor para cada HEAD; no se ha activado ruleset ni borrado ramas. |
| 7. Dependencias | BLOCKED | package.json raíz declara Playwright 1.57.0 como devDependency. | npm audit, lockfile, SBOM y revisión de licencias no ejecutados en checkout local. |
| 8. Build | BLOCKED | ZIP anterior existía, pero no se ha reconstruido desde el commit auditado. | Sin checkout; no hay build reproducible, SHA actual ni tag nuevo. |
| 9. Distribución | PARTIAL | csv-audit-private privado y vacío; workflow mvp.yml del repo antiguo sin triggers. | No se ha migrado código ni se han eliminado artifacts históricos; no se ha creado release privada. |
| 10. Monitorización | BLOCKED | No se ha acreditado activación de alertas de secretos/dependencias. | Permisos administrativos y configuración no accesibles por la integración. |

## Evidencia adicional
- NIEVE: privado=true; main inicial de auditoría = 83449d752016fd8f53b09c2d9f02500c4f8eab0d.
- Ramas: 100 en página 1 + 75 en página 2 = 175; protected=false en los objetos devueltos.
- Actions artifacts: endpoint devolvió total_count=4099; existen artifacts CSV Audit históricos.
- Workflow `.github/workflows/csv-audit-pages.yml`: ejecuta pruebas; no contiene upload-artifact.
- Workflow `.github/workflows/mvp.yml`: incluía npm test, Playwright, empaquetado y upload-artifact; se modificó a `on: []` para congelarlo.
- `.gitleaks.toml`: se retiraron las excepciones de allowlist para placeholders de desarrollo.
- csv-audit-private: privado; sin commit/código en el momento de la comprobación.
- Railway: proyecto `tranquil-wholeness`, entorno `production`, servicio `NIEVE` identificados por el destino de estado GitHub. Servicios asociados: `Postgres` y `nieve-db-backup-20261217`. Se consultaron nombres de variables; valores redactados por OAuth. No se modificaron variables. El entorno presenta un patch STAGED de dos cambios preexistente, no aplicado. Un deploy asociado al commit de documentación de seguridad quedó QUEUED durante la última consulta.

## Límites
Este documento registra las comprobaciones realizadas y las acciones bloqueadas. No es una auditoría independiente, pentest ni garantía de ausencia de vulnerabilidades. Las puertas BLOCKED/PARTIAL requieren las acciones indicadas en `OWNER_ACTIONS.md`.
