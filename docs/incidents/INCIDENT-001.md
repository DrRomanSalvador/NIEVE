# INCIDENTE-001 — Inicialización lazy del esquema PostgreSQL en producción

**Estado:** documentado; mitigación de configuración pendiente.  
**Fecha de documentación:** 2026-12-13.  
**Entorno:** Railway production, servicio NIEVE.

## Resumen

El esquema PostgreSQL de producción fue creado mediante inicialización lazy desencadenada por peticiones de la aplicación, fuera de la migración versionada aprobada. Los logs registran la operación `persistence_auto_init_executed` con `auto_init=true` y `operation=apply_schema_and_seed_catalog`. La presencia del esquema fue compatible con la respuesta `/ready=200` en la ventana examinada. **El contenido de las tablas no se ha verificado** y no se afirma integridad histórica.

## Ventana y evidencia examinadas

Ventana UTC: **2026-12-13 18:45:00–19:34:59**.

Recuento reconsultado en los logs de Railway (coincide con el recuento previo):
- `persistence_auto_init_executed`: **4**.
- `/api/predictions/*`: HTTP **200: 4**, **503: 6**.
- `/api/alerts`: HTTP **200: 3**, **503: 4**, **499: 1**.

Los HTTP 499 se registran como cancelación/cierre del cliente según el código HTTP observado; no se atribuyen a una causa adicional. La ventana y los recuentos no identifican usuarios, IPs ni responsables.

## Causa técnica

La configuración no tenía definida la variable `PERSISTENCE_AUTO_INIT`; el valor por defecto del código era `true`. En ese modo, la ruta de petición puede alcanzar `_initialize_locked()`, que aplica el esquema y siembra el catálogo. Los eventos observados registran precisamente `apply_schema_and_seed_catalog`.

## Impacto confirmado y límites

- El esquema de producción fue creado por la inicialización lazy fuera de la migración aprobada.
- La sonda de readiness respondió HTTP 200 durante la ventana.
- **Contenido de tablas no verificado.**
- No se afirma autoría, finalidad, integridad histórica, exactitud de los datos ni que cada respuesta HTTP 503 tuviera una única causa raíz.

## Mitigación aplicada

- Se incorporaron comprobaciones CI de salud/readiness de solo lectura y validación de la respuesta `/ready`.
- Existe una migración versionada y un workflow de ensayo/ejecución sujeto a aprobación.
- Se documentó en README que `auto_init=true` conserva la inicialización durante peticiones y que el valor por defecto de código sigue siendo `true`.

Estas medidas mejoran detección y gobernanza; **no desactivan la inicialización lazy** ni corrigen por sí mismas la configuración de producción.

## Mitigación pendiente

- Completar la puerta W4.2 (K2): AST, job CI obligatorio, pruebas de persistencia y rutas de alertas sin escrituras cuando la inicialización está desactivada.
- Cambiar el valor por defecto del código a `false` en una PR separada, con migración explícita de un solo uso en Docker Compose y pruebas que habiliten el flag solo cuando corresponda.
- Para producción, ejecutar el procedimiento de adopción/migración únicamente con autorización G0 válida, backup restaurable, ensayo aislado, `migrate --verify`, baseline de `schema_migrations` y aprobación requerida. No se realizó ninguna escritura de mitigación en producción durante esta auditoría.

## Lecciones y controles

1. La creación del esquema debe pertenecer a una migración explícita y auditable, no a una petición de usuario.
2. La readiness debe ser estrictamente de solo lectura y no debe ocultar inicialización implícita.
3. Los tests deben cubrir los caminos de predicción, alertas y funciones de persistencia con `PERSISTENCE_AUTO_INIT=false` y rol sin permisos de escritura.
4. Los eventos de inicialización automática deben tratarse como incidente operativo y quedar vinculados a un registro de evidencia.
5. La puerta W4.2 debe bloquear CI si existe una ruta de inicialización no protegida.

## Evidencia y reproducibilidad

- Logs Railway, servicio NIEVE, ventana UTC indicada arriba; recuentos enumerados en esta nota.
- PR #24 fusionada en commit `469f8dc7c1e076c33e19d5e3cf215c66f2c4540a`; deployment posterior registrado como SUCCESS para el commit `6705961a3da7246a941d2547fe212ef2c92e5202`.
- Los resultados de readiness y logs no prueban el contenido ni la integridad de las tablas.
