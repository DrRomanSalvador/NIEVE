# SECURITY_CERT — NIEVE

**Dictamen:** PARTIAL — NOT CERTIFIED FOR CUSTOMER DATA OR PRODUCTION PILOT  
**Fecha de revisión:** 19-12-2026  
**Alcance observado:** repositorio GitHub privado y configuración visible de Railway. No es una auditoría de penetración, certificación ISO, informe de cumplimiento ni garantía de ausencia de vulnerabilidades.

## Controles observados

| Control | Estado | Evidencia / límite |
|---|---|---|
| Repositorio privado | PASS | GitHub informa visibilidad private para DrRomanSalvador/NIEVE. |
| Código en producción | PARTIAL | Railway service NIEVE desplegado desde main, región SFO; deployment b8526acd-e08d-4dd8-b2f7-114db4f6f4d5 SUCCESS, asociado a commit 17c2a54250577ce4c570ffcf605c7f262de758ee. |
| Variables y secretos | BLOCKED | La integración OAuth solo devuelve nombres; valores redacted. No se pueden certificar valores, rotación ni ausencia de secretos en GitHub Actions. |
| Autenticación y roles admin/técnico/lector | BLOCKED | No se ha demostrado una implementación completa ni pruebas de autorización para el alcance del piloto. |
| Auditoría de accesos y cambios | BLOCKED | No se ha verificado un log inmutable y consultable de accesos/cambios. |
| CSP y seguridad del cliente | PARTIAL | Requiere revisión de cabeceras efectivas, configuración de producción y pruebas; no se certifica solo por inspección documental. |
| Validación de entradas y secretos cliente | PARTIAL | Existen controles de entrada en módulos; falta verificación E2E del flujo de carga de datos del cliente, que no está acreditado como entregado. |
| Backup | PARTIAL | Hay servicio Railway nieve-db-backup-20261217 y volumen de backup; deployment SUCCESS. No se ha verificado integridad de un backup concreto ni restauración completa. |
| Datos personales en repositorios públicos | PARTIAL | El repositorio auditado es privado; no se ha realizado escaneo exhaustivo de todo el historial, forks, artifacts, secretos de Actions y otros repositorios. |
| Entorno aislado del cliente | BLOCKED | El piloto aún no tiene entorno separado ni política contractual de retención/borrado verificada. |

## Estado de Railway consultado

- Proyecto: tranquil-wholeness.
- Entorno: production.
- Servicio NIEVE: fuente DrRomanSalvador/NIEVE, rama main, región sfo.
- PostgreSQL y volúmenes separados para base de datos, backup y raster.
- El entorno presenta un patch STAGED de dos cambios en el servicio PostgreSQL (incluye DATABASE_PUBLIC_URL). No se ha aceptado ni modificado.
- La integración no revela valores de variables; no se han copiado ni recreado secretos.

## Acciones requeridas antes de introducir datos de cliente

1. Escaneo completo Gitleaks de todas las ramas, tags y commits históricos, con revisión de excepciones.
2. Revisión/rotación de secretos en GitHub Actions y Railway por el propietario; los valores no son legibles por esta integración.
3. MFA y revisión de colaboradores/permisos GitHub y Railway.
4. Confirmar roles, autorización por recurso y registro de cambios/accesos.
5. Verificar CSP y cabeceras en el deployment exacto; ejecutar pruebas de seguridad de API y carga de ficheros.
6. Crear backup identificable del entorno de piloto y realizar restore de prueba en un destino aislado, sin tocar producción.
7. Aprobar DPA/encargo, retención, borrado, incidentes, subencargados y región de datos con revisión jurídica.

**No introducir datos confidenciales o personales del cliente hasta cerrar estas acciones y el acuerdo de tratamiento.** La situación legal y de privacidad permanece CONDICIONAL.
