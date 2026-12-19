# NIEVE — libro de evidencias del piloto

**Corte:** 2026-12-19.  
**Repositorio:** DrRomanSalvador/NIEVE, rama de documentación pilot/aramon-readiness-2026-12-19.  
**Producción:** Railway tranquil-wholeness / production, servicio NIEVE.  
**Commit observado en el despliegue más reciente:** 17c2a54250577ce4c570ffcf605c7f262de758ee.  
**Deployment:** b8526acd-e08d-4dd8-b2f7-114db4f6f4d5, estado SUCCESS.

## Evidencia existente
- README de main: documenta estado experimental, fuentes, licencias y gates científicos pendientes.
- data/MANIFEST.yaml y data/SOURCES_REGISTRY.yaml: inventarios de fuente, cobertura, licencia declarada y estado de integración.
- docs/agent/GATES.md: gates de aceptación científica.
- docs/agent/SCIENTIFIC_GATE_STATUS_2026-12-15.md enlazado desde README: gates científicos no superados.
- data/erhin_field_campaign_2013_2014.json: 44 registros, 22 sitios y 2 fechas.
- data/saih_telenivometer_historical_summaries_2025_2026.json: estadísticas resumidas, no serie bruta completa.
- Producción: el deployment consultado terminó SUCCESS; esto acredita despliegue, no validación científica ni aceptación funcional de piloto.

## Métricas y pruebas
No se adjuntan métricas de backtest del piloto: no hay dataset histórico del cliente. No se ha ejecutado aquí una nueva suite de pruebas, ni se han capturado screenshots, ni se ha generado un PDF de validación. Los informes futuros deben adjuntar logs de CI, artefactos, checksums y capturas reales con fecha y SHA.

## Evidencia pendiente
- Dataset de cliente autorizado y checksum; diccionario de datos.
- Registro de validación de encoding, unidades, huecos y duplicados.
- Protocolo de backtest congelado y particiones selladas.
- Resultados MAE/RMSE y ROS con N y cobertura.
- Capturas de dashboard con datos reales y etiqueta de procedencia.
- PDF final, manual revisado, tests E2E y acta de aceptación.
- Licencias/consentimientos escritos de cada fuente usada.

No se han inventado resultados, capturas, licencias ni datos de cliente.

## Evidencia LIVE-ARAMON añadida — 19-12-2026

- Repositorio y base de trabajo: `DrRomanSalvador/NIEVE`; rama `pilot/live-aramon-2026-12-19`, creada desde el head de la auditoría pública #187.
- Documentos creados: `SOURCES.md`, `DATA_CONTRACTS.md`, `ALERTS.md`; actualizados `PILOT_PROPOSAL.md`, `PILOT_PLAN.md`, `USER_GUIDE.md`, `VALIDATION_REPORT.md`, `DATA_LICENSES.md`, `ARAMON_ONE_PAGER.md`.
- AEMET: páginas oficiales observadas el 19-12-2026 para Formigal-Sarrios (9445L; 1800 m; 42.762500, -0.3927778) y Panticosa-Petrosos (9451F; 1850 m; 42.704444, -0.275278) muestran observaciones horarias de últimas 24 h y resúmenes diarios de últimos 7 días. La predicción de montaña del Pirineo Aragonés publica narrativa diaria de precipitación, cota de nieve, temperatura y viento. Se han añadido adaptadores para observación horaria y predicción diaria; no se ha verificado todavía una ejecución backend ni medido latencia de publicación a ingesta.
- AEMET nota legal: permite reutilización comercial de documentos sujetos a la nota, con atribución y conservación de metadatos; productos con condiciones adicionales requieren revisión.
- Open-Meteo Free: términos explícitos de no comercial; excluido de la vía comercial de piloto.
- ECMWF Open Data: CC BY 4.0, reutilización comercial permitida con atribución; producción sigue con bloqueo de persistencia NWP según README.
- Sentinel: aviso legal de datos permite uso comercial abierto con atribución; el raster no se ha descargado como parte de esta ejecución.
- Aramón: derechos de extracción/redistribución comercial no acreditados; no se ha ingerido el parte actual, estados de pistas/remontes ni webcams en esta ejecución.
- Código añadido en PR #188: parser AEMET diario, ingesta continua en PostgreSQL, estado de dos estaciones, vista frontend y exportaciones CSV/PDF con procedencia. Todo está pendiente de CI y no está desplegado en producción.
- Capturas de UI, logs de ingesta de producción, descargas/reaperturas de PDF/CSV, prueba de email y diez comprobaciones oficiales: **no generadas/no ejecutadas**. No se inventan.

La consulta de documentación y páginas públicas demuestra condiciones de licencia y disponibilidad de páginas, no que un conector haya ejecutado una ingesta o que el panel de producción haya sido actualizado.

## ARAMON-CLOSE — intervención en `valuation-up-20261219`

- Cuenta utilizada por la conexión GitHub: `aramonnieve`. Permiso de repositorio: `write`.
- Rama confirmada: `valuation-up-20261219`. HEAD observado después de los cambios: `7966cfd2ffbe4974cf0706097d1c1b7596ef752d`.
- `playwright.config.js`: matriz reducida a `chromium-desktop` (1440×900) y `chromium-mobile` (390×844); Firefox y WebKit retirados de la matriz.
- `.github/workflows/e2e-manual.yml`: runner fijado a `ubuntu-24.04`, instalación de Chromium únicamente, ejecución explícita de los dos proyectos y retención de artefactos durante 1 día.
- `.github/workflows/tests.yml`: jobs fijados a `ubuntu-24.04`.
- No se ejecutó Playwright localmente. Las dos pruebas funcionales pendientes no se declaran corregidas ni PASS.
- No se consultó billing: la conexión disponible no expone un método autorizado para los endpoints de billing. Por tanto no se acredita saldo ni coste de Actions.
- Push observado: workflow `.github/workflows/mvp.yml`, run `50519064768`, conclusión `failure`, 0 jobs; el workflow contiene `on: []`. No es un resultado de `tests.yml` ni de Playwright.
- No se ha lanzado `e2e-manual.yml`.
- El comprobador disponible `scripts/check_links.py` solo valida enlaces locales. No se han identificado/corregido los tres enlaces externos fatales ni se ha generado `GOVERNANCE_LOCAL.log`.
- `COMMERCIAL_BUILD_PROOF.md` permanece en estado NOT YET GENERATED. No se ha construido ZIP ni ejecutado el grep; no se afirma 0 coincidencias.
- `SBOM.json` es un inventario parcial de declaraciones directas, no un SBOM transitivo. No se ha ejecutado `cyclonedx-py environment` ni generado SBOM npm.
- No se ha hecho merge, despliegue, cambio en Railway ni acceso a PostgreSQL.

**Resultado de esta intervención:** configuración de matriz y runners actualizada en la rama; ejecución local, validación de los dos tests, governance, ZIP comercial, SBOM transitivo y E2E remoto siguen pendientes. No declarar CI verde.

## ARAMON-CLOSE — recuperación de CI, 19-12-2026 17:47 UTC

- PR: #192, rama `valuation-up-20261219`, HEAD probado `6e657a53eda3ea6d9f2a41e7d2600694739bcf43`.
- Run `50519143923` (`.github/workflows/tests.yml`, evento pull_request), intento 1 y reintento 2: ambos `failure`. En el segundo intento, jobs `test`, `postgres-integration` y `postgis-schema-integration` finalizaron FAILURE.
- Run `50519143825` (`.github/workflows/free-execution.yml`): job `policy` FAILURE.
- Se intentó recuperar logs de los cuatro jobs, también tras el reintento. GitHub devolvió `404 BlobNotFound`; la API de steps devolvió listas vacías. No se conoce la causa exacta de los fallos.
- Comprobación estática reproducida sobre `scripts/validate_free_execution.py`, `.github/workflows/free-execution.yml` y `.github/workflows/tests.yml` del mismo HEAD: no se detectaron violaciones de las reglas que el script comprueba. Esto no sustituye la ejecución real del script en runner ni explica el fallo del job.
- El reintento se hizo solo sobre los jobs fallidos del workflow fast-ci; no se inició el E2E completo.
- No se ha consultado billing. En cumplimiento del gate de coste, no se despachó `e2e-manual.yml`.
- La matriz Chromium desktop/móvil y runners `ubuntu-24.04` siguen configurados. Los dos E2E funcionales no se han ejecutado y no se declaran corregidos.
- ZIP comercial, grep de cero coincidencias, SBOM transitivo y `GOVERNANCE_LOCAL.log`: no generados.
- No se ha identificado con evidencia cuáles son los tres enlaces externos fatales; no se han alterado enlaces por conjetura.
- No se ha fusionado ni desplegado. Sin cambios en main, Railway o PostgreSQL.

**Resultado de recuperación:** BLOCKED. La causa de los fallos CI no es observable con los logs/steps que GitHub expone a esta conexión. No afirmar CI verde ni coste cero total.


## P0-RAILWAY-CLOSE — actualización 2026-12-19

- Repositorio verificado: `aramonnieve/NIEVE`; la cuenta conectada `aramonnieve` no tiene acceso al repositorio alternativo `DrRomanSalvador/NIEVE`. Rama: `valuation-up-20261219`.
- Commit base de esta intervención: `de0a50b63cf8ee093dfca3b286bd8318739f84f5`.
- P0: inspección de `frontend/app.js` confirma que `configureRuntimeMode()` solo habilita modo no comercial si `/api/health` contiene explícitamente `pilot_commercial_mode: false`. El fixture anterior solo enviaba `build_sha`; el frontend entraba en modo comercial y no solicitaba predicción. Corregido el fixture en `frontend/e2e/p0-executive.spec.js` para incluir `pilot_commercial_mode:false` y `mode:"demo"`. La aserción de línea 43 se conserva sin cambios.
- Commit de corrección P0: `89f6cef69667aa8fd7040f01abc8e419ac50b8a5`.
- E2E previo a la corrección, run `50524458875`: Chromium desktop y móvil; 34 passed, 2 failed (ambos P0), 6 skipped. Evidencia: [run 50524458875](https://github.com/aramonnieve/NIEVE/actions/runs/50524458875), artefacto [nieve-e2e-summary](https://github.com/aramonnieve/NIEVE/actions/runs/50524458875/artifacts/17323609481), SHA-256 `3ed03eebf8fb658b76b644e8001f76c05c71e486e0ae0b0615b096a39cb20214`. Logs confirman screenshot y trace para desktop y móvil.
- CI en commit base, run `50524464859` (`fast-ci`): jobs `test`, `postgres-integration` y `postgis-schema-integration` todos SUCCESS. No corresponde al commit de corrección P0; se debe esperar el run nuevo tras el push.
- Fuentes según `data/SOURCES_REGISTRY.json`: AEMET 9445L/9451F DEGRADED; ECMWF AIFS/AIFS ENS DEGRADED; CLMS SCE 500m DEGRADED; Sentinel-2 DEGRADED; Copernicus DEM y OSM DEGRADED. SAIH, BPA, NOAA GFS, GFSC, Sentinel-1, Sentinel-3, Landsat, NSIDC AMSR2, ERA5-Land y CERRA-Land BLOCKED. Estos estados son inventario declarado, no prueba de ejecución live ni dictamen legal.
- ZIP comercial, allowlist, grep de cero coincidencias y SHA-256 del ZIP: NO GENERADOS / NO VERIFICADOS.
- Railway: workspace en plan TRIAL. Lectura de facturación: uso a precio de lista $0.32, bill actual $0.00 por créditos aplicados, saldo de créditos $4.36 y proyección actual $0.00. Esto no garantiza coste cero futuro ni coste marginal cero de un staging. No se ha creado staging, servicio, volumen ni base de datos. Estado: `DEPLOY_BLOCKED`; producción y PostgreSQL de producción no modificados.
- No se declara gasto total de GitHub Actions de 0,00 €; no se ha verificado el billing de GitHub.


### Resultado tras commit P0 — 19-12-2026

- Commit posterior de evidencia: `7c01dfd693726f70821083176f74efd87cf783f5`.
- La conexión GitHub no ha devuelto ningún workflow run asociado a los commits `89f6cef69667aa8fd7040f01abc8e419ac50b8a5` ni `7c01dfd693726f70821083176f74efd87cf783f5` (eventos push y pull_request consultados). No hay ejecución acreditada de CI/E2E sobre el fixture corregido. No declarar la corrección P0 como PASS.
- El run E2E disponible `50524458875` se ejecutó sobre el SHA anterior `de0a50b63cf8ee093dfca3b286bd8318739f84f5`; por tanto, sigue siendo evidencia del fallo anterior, no de la corrección.
- No se ha generado ZIP comercial. El script `scripts/check_commercial_zip.sh` existe, pero no se dispone de archivo ZIP que someter al grep. No hay SHA-256 de build comercial.
- No se ha creado ni desplegado Railway staging. `DEPLOY_BLOCKED` se mantiene: el bill consultado es $0.00 en plan Trial por créditos, con $0.32 de uso a precio de lista; no acredita coste futuro cero.
