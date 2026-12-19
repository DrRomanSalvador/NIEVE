# VALUATION_DELTA — NIEVE

**Fecha:** 2026-12-19  
**Rama:** `fix/valuation-gaps`  
**SHA base y producción:** `0d2fcbb0baff0d2c3dddb80ad0915116752b95f5`  
**Deployment Railway:** `1d05f65a-fbb7-486c-9036-569031a5c5b9` — `SUCCESS`  
**Regla:** no se modifica el precio. Solo se reconoce eliminación de descuento cuando el fix está probado en el SHA de corrección.

## Evidencia de reproducción

- Railway registra el deployment anterior como `main`, commit `0d2fcbb0baff0d2c3dddb80ad0915116752b95f5`, estado `SUCCESS`.
- GitHub Actions en ese SHA: `fast-ci` run `50526625611` y `free-execution-policy` run `50526625664`, ambos `SUCCESS`.
- En `fast-ci`: `test`, `postgres-integration` y `postgis-schema-integration` terminaron en `SUCCESS`.
- No hay ejecución E2E Chromium desktop/móvil asociada a ese SHA en la lista de Actions consultada.
- `.github/workflows/mvp.yml` declara `on: []`: el flujo MVP no tiene triggers.
- El inventario `backend/app/catalog.py` contiene 147 pistas, incluidas entradas de Panticosa; eso no implica que la API las sirva.

## Delta por error

| # | Error | Fix / estado en esta rama | Prueba disponible | Descuento que elimina | Descuento que permanece |
|---|---|---|---|---|---|
| 1 | README cita SHA antiguo | **Corregido documentalmente**: README identifica el deployment real y SHA base | Railway deployment registry: ID `1d05f65a-fbb7-486c-9036-569031a5c5b9`, commit `0d2fcbb0baff0d2c3dddb80ad0915116752b95f5`, SUCCESS | Descuento por trazabilidad documental de deployment, sujeto a revisión del commit de esta rama | Ninguno sobre ejecución funcional |
| 2 | STATE cita SHA/deployment antiguos | **Corregido documentalmente**: STATE actualizado al SHA y deployment observados; CI separado por SHA | Lectura Railway y GitHub Actions del SHA exacto | Descuento por inconsistencia del registro de estado | La corrección aún debe pasar CI en esta rama |
| 3 | SECURITY_CERT cita `17c2a542` | **Corregido documentalmente** al deployment exacto; estado sigue PARTIAL y explícitamente no certifica seguridad | Railway deployment registry | Descuento por referencia obsoleta | Auditoría de seguridad, RBAC, CSP, secretos y restore siguen sin completar |
| 4 | E2E no acreditado en SHA exacto | **EN EJECUCIÓN** sobre el candidato de corrección; workflow ampliado a Chromium desktop/móvil y captura de Formigal/Panticosa | Run `50532065645` en cola al actualizar este informe; no se atribuye PASS | Ninguno todavía | Run terminal SUCCESS, pruebas no omitidas, artefactos y SHA exacto |
| 5 | RESORTS solo Formigal | **FIX DE CÓDIGO INCORPORADO**: Panticosa usa coordenadas base oficiales de OMA, convertidas desde ETRS89 / UTM 30N | Tests añadidos; CI del candidato aún pendiente | Ninguno hasta PASS | Validación de coordenadas, tests y revisión del uso como punto de previsión, no como geometría de pistas |
| 6 | /api/stations solo Formigal | **FIX DE CÓDIGO INCORPORADO**: devuelve Formigal y Panticosa con procedencia de coordenadas | Test de contrato añadido; CI pendiente | Ninguno hasta PASS | Test HTTP 200 y payload validado en candidato |
| 7 | /api/pistes rechaza Panticosa | **FIX DE CÓDIGO INCORPORADO**: filtro acepta ambos resorts; el catálogo devuelve 46 pistas Panticosa y mantiene geometrías/elevaciones no verificadas | Test añadido para 46 registros, geometría null y estado no verificado; CI pendiente | Ninguno hasta PASS | Ejecución del test y revisión de que no se publican geometrías oficiales inexistentes |
| 8 | GET /api/forecast no acreditado | **FIX DE CÓDIGO INCORPORADO**: nuevo contrato `station`, `generated_at`, `sources`, `data[]`; 503 de fuente se expresa con null y lista vacía, sin ocultar 403 comercial | Tests añadidos para ambos resorts, ausencia de fuente y bloqueo 403; CI pendiente | Ninguno hasta PASS | HTTP 200 y payload comprobados en candidato mediante CI |
| 9 | ZIP comercial no generado | **ABIERTO / BLOQUEADO**. COMMERCIAL_BUILD_PROOF conserva estado NOT GENERATED; no se ha creado artefacto | No existe ZIP/hash/grep de artefacto en esta intervención | Ninguno | Allowlist, build reproducible, exclusión física, grep 0 y SHA-256 |
| 10 | SBOM parcial | **ABIERTO**. SBOM_STATUS identifica inventario parcial; no se ha regenerado | Inspección de SBOM_STATUS.md; no hay generación nueva | Ninguno | SBOM transitivo Python y frontend, versiones/licencias/hashes |
| 11 | Titularidad no certificada | **ABIERTO**. No se ha certificado cesión completa ni exclusividad | No se han revisado contratos/cesiones firmados ni cadena completa de contribuciones | Ninguno | Cadena de titularidad y contratos; mantener “titular reclamante” hasta evidencia |
| 12 | Seguridad no certificada | **ABIERTO**. SECURITY_CERT sigue PARTIAL; no se ha ejecutado restore aislado ni auditoría integral | Documento de límites y evidencia Railway de deployment | Ninguno | Restore, RBAC, CSP, secretos, dependencias, privacidad y revisión independiente |
| 13 | Aramón bloqueado | **ABIERTO**. Los datos operativos y contenidos Aramón permanecen link-only sin permiso acreditado | Documentación de licencia/alcance en repo | Ninguno | Autorización escrita y derechos de uso/redistribución |
| 14 | Open-Meteo Free no comercial | **ABIERTO para uso comercial**. Se mantiene la restricción; no se declara elegibilidad comercial | README y SBOM/commercial gate documental; la API incluye bloqueo comercial runtime | Ninguno | Fuente comercial licenciada o sustituto con derechos demostrados; ZIP sin referencias prohibidas |

## Resultado de la reproducción

El CI del SHA base demuestra tests Python y suites PostgreSQL/PostGIS verdes en GitHub Actions. El candidato añade fixes de API y tests, con `fast-ci` y E2E Chromium desktop/móvil activados en la rama; sus ejecuciones siguen pendientes al corte de este informe. No se acredita aún el ZIP comercial, el SBOM transitivo, la titularidad ni la seguridad integral. El mensaje de merge del commit no sustituye los artefactos y ejecuciones exigidos por esta auditoría.

## Criterio de valoración

**No se elimina ningún descuento técnico de cobertura, E2E, distribución, SBOM, titularidad o seguridad en esta intervención.** Las tres correcciones documentales reducen el riesgo de trazabilidad y de referencias obsoletas, pero no justifican una subida de precio.

**Precio:** sin cambios.  
**Estado:** FIXES PARCIALMENTE DOCUMENTALES / BLOQUEADOS EN VALIDACIÓN.
