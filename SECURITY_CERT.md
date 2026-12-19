# NIEVE — evaluación de seguridad del piloto

**Estado: PARTIAL — NO ES UNA CERTIFICACIÓN DE SEGURIDAD.**  
**Corte:** 2026-12-19.\n**Deployment de referencia verificado:** `1d05f65a-fbb7-486c-9036-569031a5c5b9` / `0d2fcbb0baff0d2c3dddb80ad0915116752b95f5`.

## Evidencia comprobada
- Repositorio aramonnieve/NIEVE. La visibilidad y el inventario completo de colaboradores/ramas no se certifican en esta evaluación.
- Servicio Railway NIEVE en proyecto tranquil-wholeness, entorno production; deployment observado: SUCCESS, commit 0d2fcbb0baff0d2c3dddb80ad0915116752b95f5, deployment 1d05f65a-fbb7-486c-9036-569031a5c5b9 (rama main; comprobado en Railway el 19-12-2026).
- Servicio de aplicación tiene variables configuradas; la integración OAuth devuelve solo nombres y redacta valores. No se han leído ni divulgado secretos.
- PostgreSQL y un servicio denominado nieve-db-backup-20261217 existen en el entorno. La mera existencia del servicio de backup no demuestra restauración probada.
- La configuración del servicio monta un volumen persistente para raster. PostgreSQL tiene un volumen de datos.

## No verificado / bloqueos
- No se ha realizado restauración de backup en un entorno aislado ni comparado integridad.
- No se ha auditado exhaustivamente el historial Git completo, todas las ramas/tags y todos los artefactos.
- No se han inspeccionado secretos de GitHub Actions; el endpoint de secretos no está disponible en esta integración.
- No se han inspeccionado valores de variables Railway (redactados para OAuth).
- No se ha demostrado RBAC admin/técnico/lector ni un registro de accesos/cambios completo.
- No se ha ejecutado un test integral de CSP, secretos en cliente, validación de entradas, dependencias y superficie de API en esta sesión.
- No se ha completado una evaluación de privacidad, retención, subencargados ni contrato de tratamiento.

## Controles exigidos antes de piloto con datos del cliente
1. Rotación de cualquier credencial que aparezca en historial o logs; nunca basta con borrar el commit.
2. Secret scanning sin excepciones que oculten secretos reales y revisión de alertas.
3. RBAC y auditoría de accesos/cambios probados.
4. Backup con checksum y restauración en entorno aislado documentada.
5. Pruebas de CSP, CORS, autenticación, autorización, límites y validación de CSV/GeoJSON.
6. Contrato, base jurídica, minimización, retención, borrado y canal seguro de intercambio de datos.
7. Revisión independiente de seguridad antes de datos operativos.

No se declara el sistema seguro para producción ni apto para decisiones críticas.


## LIVE-ARAMON — límites de seguridad y operación (19-12-2026)

Esta ampliación no es una certificación. No se han modificado secretos ni variables de Railway, no se ha aplicado migración en producción y no se ha enviado correo.

Pendiente antes de habilitar piloto multiusuario: roles admin/técnico/lector con autenticación real; autorización por recurso; audit log append-only; gestión de secretos y rotación; política de retención; backup y restore ensayados; revisión de exposición de endpoints/exportaciones; protección de datos personales en logs; prueba de email y SPF/DKIM/DMARC. El token de ingesta existente no equivale a un sistema completo de roles.
