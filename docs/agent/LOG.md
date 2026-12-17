# Agent audit log

## 2026-12-13 — Continuación, gobernanza y descubrimiento OSM

- [VERIFICADO] PR #24 fusionada en main con SHA 469f8dc7c1e076c33e19d5e3cf215c66f2c4540a. Incluye C6/C7: ledger, claim/provenance lint, guardia de protegidos, Gitleaks, pip-audit, SBOM, licencias, comprobación de enlaces, README y CHANGELOG. Evidencia: ci-main-505.
- [VERIFICADO] CI main #505, run 49154817858, terminó SUCCESS en el SHA de merge; test, PostgreSQL, PostGIS, browser E2E, governance, Railway read-only health y commercial-package terminaron SUCCESS. Evidencia: ci-main-505.
- [VERIFICADO] Railway deployment 82830110-15aa-41e3-a1af-cfdf9983b496 terminó SUCCESS sobre el SHA 469f8dc7; NIEVE y Postgres quedaron online, 1/1 réplicas, pendingWork=0. Evidencia: railway-deploy-8283.
- [VERIFICADO] El entorno Railway conserva un fallo histórico 6cbb16ba-b2fa-46ee-9af8-20d10d206f16; el estado actual informa 0 warnings y 0 criticals. No se ocultó ese histórico.
- [VERIFICADO] PERSISTENCE_AUTO_INIT no aparece en los nombres de variables del servicio; el código aplica el valor por defecto true. No se cambió ninguna variable.
- [VERIFICADO] Los GET de /api/health, /health y /ready en CI #505 respondieron HTTP 200 y ready, con schema_ready=true y PostGIS 3.7.0. Se ejecutaron a las 19:41:40Z, mientras el nuevo deployment aún estaba BUILDING, antes de que Railway informara SUCCESS a las 19:42:03Z. No se consideran una comprobación posterior al estado SUCCESS. Evidencia: production-probe-1941-predeploy.
- [AUSENTE / NO VERIFICADO] No se ha repetido un GET de /health y /ready después de que Railway reportara SUCCESS a las 19:42:03Z.
- [VERIFICADO] C6: claim_lint, provenance_lint, guardia de hashes protegidos, Gitleaks y pip-audit pasaron. SBOM CycloneDX e inventario de licencias se generaron. El link-check terminó, pero los endpoints externos que devolvieron HTTP 503 permanecen UNVERIFIED.
- [VERIFICADO] C9/H3: el resolver ejecutó primero el control Baqueira Beret: 831 elementos, un polígono landuse=winter_sports, 580 objetos aerialway y 250 piste:type; control PASS.
- [VERIFICADO] El AOI objetivo 42.77,-0.36 con radio Overpass 15000 m devolvió 1433 elementos/geometrías, seis polígonos landuse=winter_sports, 688 aerialway, 739 piste:type y 590 features con nombre. Polígonos: Formigal way/27163365; Panticosa way/27163382; Le Somport way/758138466; Artouste way/1041621662; Candanchú relation/3478130; Astún relation/3479356. Evidencia: phase5-osm-resolver-491; artefacto 16693231903.
- [VERIFICADO] Los tests push y pull_request de la rama C9 terminaron SUCCESS sobre c3296b3fca94cdb09045c4432f0a07628217bcd6. PR #14 sigue abierta y basada en release/v0.6.2-prep; C9 aún no está integrado en main.
- [MODELADO] Los polígonos OSM son candidatos cartográficos, no límites oficiales ni evidencia de apertura, seguridad, estado físico o espesor de nieve. No se eligió una estación ni se integró la geometría en el motor.
- [VERIFICADO] No se ejecutó migración, backup/restore, escritura de prueba ni cambio de configuración Railway. El despliegue fue automático tras el merge; no hubo despliegue manual.
- [AUSENTE / NO VERIFICADO] G0 no habilita Fase 2: propietario y estación aparecen entre corchetes, y se declaran dos estaciones en el mismo campo. No se ejecutó ninguna migración.
- [VERIFICADO] La PR #23 quedó cerrada sin merge; su trabajo alternativo de C6 fue sustituido por la PR #24. La PR #17 se actualiza sobre el árbol actual de main para eliminar el handoff obsoleto.

## Autocomprobación H6

- No se hicieron commits nuevos durante la espera del CI main #505.
- PR #24 se fusionó después de que el push run #501 sobre su SHA de cabeza terminara SUCCESS. El duplicado del evento pull_request, run #502, seguía en cleanup; el merge SHA pasó después el CI main #505 completo. Se registra esta circunstancia, no se presenta el run #502 como verde.
- No se generó ni descargó ningún dump de producción; no se leyó ni imprimió DATABASE_URL_PROD.
- No hubo escrituras de base de datos en producción ni cambios de variables Railway.
- Los nuevos hechos VERIFICADO se incorporan al evidence ledger con sus hashes de salida.

- [VERIFICADO] CI #509 (run 49155326498) completó tests, PostgreSQL, PostGIS, browser E2E, health y commercial-package; governance falló únicamente en lychee porque encontró cero enlaces con failIfEmpty=true. Se corrige añadiendo enlaces verificables al README; no se deshabilita el control. Evidencia: ci-pr17-509-link-check-fail.

## ERHIN histórico — adquisición real (2026-12-17)

- [VERIFICADO] 243 entradas en `data/erhin_historical_acquisition_manifest.json`: ver `docs/ERHIN_HISTORICAL_ACQUISITION.md` para el desglose por categoría, con SHA-256 por documento.
- [VERIFICADO] Migración 20261217_002 probada en PostGIS 16 efímero (upgrade, reaplicación, rollback, re-upgrade). No aplicada en producción.
- [AUSENTE / NO VERIFICADO] gis.miteco.gob.es: robots.txt inalcanzable; no se descargó SHP/GML. Series numéricas VAFN y semanales ASTER no extraídas.
