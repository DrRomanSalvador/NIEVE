# Changelog

## Unreleased
- Visor: estado de persistencia obtenido de /ready y banner explicativo cuando no está ready.
- Demo reproducible desde clon limpio con Docker Compose y medición de tiempo de arranque en CI.
- Generación CI de deck PPTX de ocho diapositivas y one-pager PDF.
- FAQ técnica, acuerdo de piloto y guion de demostración con planes alternativos.
- Gobernanza: ledger de evidencia, claim/provenance lint, guardia de ficheros protegidos, auditoría de dependencias, SBOM, licencias y comprobación de enlaces.

## 0.6.1
- Versión de modelo y software vigente antes de la preparación de la siguiente release.
- Persistencia PostgreSQL/PostGIS, readiness y captura meteorológica con identidad canónica SHA-256.
- No representa una validación científica ni una release operativa.


## Unreleased — guarded persistence initialization

- Default `PERSISTENCE_AUTO_INIT` to false.
- Add a one-shot Docker Compose migration service before the API service.
- Extend the AST guard for initialization DDL, catalogue seed DML and alternate init.sql file-read paths.
- Add a clean-process regression test for the fail-closed default.
