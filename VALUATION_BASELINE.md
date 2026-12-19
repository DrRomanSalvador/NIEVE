# VALUATION BASELINE — NIEVE

**Corte:** 19-12-2026 UTC  
**Base congelada:** `280ce77601d9e4aaab37ad70ed7f040da4445abc`  
**Producción:** Railway deployment `d54d865f-7531-4761-8f43-7d13dbf2e50f`, estado `SUCCESS`, asociado a `main` y al SHA anterior.  
**Estado de esta rama:** documentación de diligencia; no desplegar ni fusionar automáticamente.

## Alcance acreditado

- Repositorio privado `DrRomanSalvador/NIEVE`; commit desplegado identificado por SHA.
- Railway: servicio NIEVE live, dominio `nieve-production.up.railway.app`, región SFO, volumen raster 500 MB.
- Railway conserva un cambio de entorno en estado STAGED (`a7d5d092-cf0f-4fcc-80a8-898f4bc18daa`): dos cambios en Postgres y `DATABASE_PUBLIC_URL`. No se ha aplicado ni modificado.
- El pipeline CI del SHA tiene resultados mixtos: el job `test`, `postgres-integration`, `w42-audit` y `postgis-schema-integration` terminaron SUCCESS; `browser-e2e` terminó FAILURE. Los probes ECMWF y Aramón aparecen SKIPPED. El workflow global no se considera verde.
- AEMET: adaptadores de estación y montaña están en el código fusionado; no se ha acreditado en este corte una serie backend de ingestas, latencia o cobertura medida.
- ECMWF Open Data: la licencia CC BY 4.0 permite reutilización comercial con atribución en el subset aplicable; la persistencia NWP en producción sigue bloqueada por falta de esquema según README.
- CLMS: catálogo y productos están registrados; el raster de producto no se ha descargado ni validado en un pipeline operativo completo.
- Aramón: no se integra ni almacena su contenido sin autorización escrita. Solo enlace externo.
- Open-Meteo Free: excluido de cualquier build comercial.

## No acreditado

- Titularidad exclusiva y cadena completa de cesiones de todos los componentes.
- SBOM completa con dependencias transitivas, versiones resueltas, hashes y licencias.
- Backtest independiente del predictor NIEVE sobre espesor/SWE local o ROS.
- Métricas MAE/RMSE/bias/precision/recall del predictor principal.
- Forecast AIFS persistido y consumido por el predictor en producción.
- Raster CLMS descargado, QA reproducible, almacenado y mostrado en producción.
- Latencia publicación→ingesta, cobertura real por variable, fiabilidad temporal o disponibilidad contractual.
- Exportaciones CSV/PDF descargadas y reabiertas desde producción; alertas persistentes deduplicadas; email saliente; capturas de producción archivadas.
- Oferta comercial aceptada, cliente, contrato, SLA, ingresos o ahorro demostrados.

## Decisión de valoración

No se aumenta la tasación por esta rama documental. La referencia previa de 4.000–6.000 € se conserva solo como estimación interna orientativa de reposición técnica, no como tasación independiente, precio de transmisión ni oferta de compra. El valor de transmisión no es cuantificable con la evidencia actual. El precio de piloto de 9.500–12.500 € es un objetivo contractual condicionado a alcance, derechos, datos del cliente y aceptación; no es valor actual del activo.

## Integridad y cambios

Esta rama parte exactamente del commit desplegado. No modifica `main`, Railway, base de datos, variables ni producción. PR #190 permanece abierta y PR #191 está cerrada sin merge; ninguna se integra por esta ejecución. Cualquier integración posterior exige CI completo en el SHA candidato y revisión explícita del impacto de autodeploy.

## Fuentes de evidencia

- Commit: https://github.com/DrRomanSalvador/NIEVE/commit/280ce77601d9e4aaab37ad70ed7f040da4445abc
- CI tests: https://github.com/DrRomanSalvador/NIEVE/actions/runs/50507888284
- PR #190 (no fusionada): https://github.com/DrRomanSalvador/NIEVE/pull/190
- PR #191 (cerrada, no fusionada): https://github.com/DrRomanSalvador/NIEVE/pull/191
- Railway deployment: `d54d865f-7531-4761-8f43-7d13dbf2e50f`


## FULL-CLOSE update — 19-12-2026

- Fast CI workflow has been separated from manual E2E, but no current-branch run has completed; CI is not PASS.
- Browser E2E assertions remain unresolved; the historical 18 failures are documented in CI_FINAL_LOG.md.
- Commercial ZIP and grep proof have not been generated. A ZIP scanner script exists, but no archive is certified.
- Open-Meteo runtime fail-closed gate from PR #191 has been copied selectively into this branch's backend and frontend code; it has not been tested or merged to main. Physical removal of the legacy adapter has not been done; the commercial ZIP remains blocked.
- DATA_REQUEST_PACK.md contains formal drafts for ERHIN, CHE-SAIH and Aramón; they have not been sent and no permission is claimed.
- scripts/backtest_nieve.py is prepared for independent data and fails closed on empty/ineligible data or fewer than five seasons; no real backtest has run.
- SBOM remains partial and non-transitive; AUTHORS.md records the 100-commit and branch-ref audit scope and limits.
- No valuation uplift: replacement 4.000–6.000 € (internal estimate), transfer N/D, pilot 9.500–12.500 € conditional.
