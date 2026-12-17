# Release checkpoint — 15 diciembre 2026

## Estado de release

- Main: 5c367b4451586dc7e8eb72b89c7d2cf71f4e5cad (PR #89).
- Railway deployment: d3db6a71-d1ec-46c6-9d99-c83aaa59da37, SUCCESS, región SFO, commit 5c367b4451586dc7e8eb72b89c7d2cf71f4e5cad.
- Railway: NIEVE y PostgreSQL ONLINE, una réplica cada uno, sin warnings, críticos ni fallos recientes en el último estado consultado.
- CI main push #1562, run 49568351357: w42-audit SUCCESS; test SUCCESS; PostGIS schema integration SUCCESS; PostgreSQL integration SUCCESS; browser-e2e IN_PROGRESS; governance IN_PROGRESS; ECMWF live probe SKIPPED. No declarar verde global hasta completar todos los jobs.
- CI exact-head PR #82: 7/7 SUCCESS. PR #82 integró derivados de pendiente, orientación y bandas de elevación desde CNIG MDT05, con NoData y procedencia.
- PR #86 alineó README/STATE/checkpoint; PR #89 corrigió claim-lint y retiró metadatos volátiles del README.

## Runtime de producción verificado

[VERIFICADO] El job w42-audit de CI main #1562 hizo consultas HTTP de solo lectura y confirmó:
- build SHA servido: 5c367b4451586dc7e8eb72b89c7d2cf71f4e5cad (coincide con GITHUB_SHA).
- /ready: ready.
- PERSISTENCE_AUTO_INIT=false.
- DATA_MODE=demo.
- INGESTION_SCHEDULER_ENABLED=false.
- ENABLE_GEOPROCESSING_API=false.
- commercial_forecast_configured=false.

La aplicación está disponible técnicamente, pero el motor meteorológico/nivológico está en modo demo sintético y no existe previsión comercial activa. No se hicieron escrituras de prueba ni migraciones en PostgreSQL de producción.

## Producto realmente ofertable

**Oferta comercializable:** piloto técnico de evaluación de datos públicos y procedencia en modo sombra, con duración orientativa de 4–8 semanas y presupuesto individual tras delimitar alcance.

Entregables: inventario de fuentes, matriz de cobertura/frescura/licencia, consultas reproducibles, registro de ausencias y discrepancias, y un informe final con requisitos para integración posterior.

- P0: herramientas ejecutivas y motor experimental limitado a Formigal; modo demo sintético en producción.
- P1: panel de consulta de fuentes públicas. La cobertura puede incluir Formigal, Panticosa y cuenca del Gállego, según proveedor y producto. No implica predicción por pista en esos ámbitos.
- CNIG MDT05: consulta WCS y derivados de terreno; no mide nieve ni certifica geometrías de pista.
- ECMWF: adaptador IFS/AIFS integrado y desactivado. CI exact-head #1539 descargó tres productos GRIB2 del mismo ciclo 2026-12-15 06:00 UTC. Solo hay un ciclo distinto; la activación requiere tres ciclos distintos, quedan dos. No hay migración NWP ni escrituras ECMWF en producción.
- Open-Meteo: previsión comercial no configurada; el endpoint gratuito no se utiliza en un servicio de pago.
- Aramón: el parte histórico público requiere revisión de derechos antes de su reutilización comercial.
- No hay espesor medido en cada pista, backtest externo independiente, calibración por pista ni validación de precisión científica. No se ofrecen apertura/cierre, seguridad, aludes ni decisiones operativas.

## Condiciones contractuales pendientes

No hay tarifa aprobada ni precio publicado. Antes de firmar o cobrar deben completarse proveedor/cliente, precio, impuestos, alcance, responsabilidades, tratamiento de datos, propiedad intelectual y forma de pago, además de revisión jurídica del disclaimer y acuerdo de piloto. Las licencias de cada fuente se aprueban por producto concreto; acceso público no implica derecho comercial.

## PRs abiertas en el checkpoint

- PR #83: métricas de precipitación/cobertura y calibración leakage-safe; no fusionada.
- PR #85: Sentinel-2 COG; no fusionada.
- PR #91: paquete comercial; pendiente de CI/revisión.

## Límites operativos

- No aplicar el patch Railway staged a7d5d092-cf0f-4fcc-80a8-898f4bc18daa: añade proxy TCP público al puerto 5432 y DATABASE_PUBLIC_URL; no es necesario para el piloto.
- No abrir credenciales ni aceptar términos de proveedores en nombre del titular.
- Mantener issue #78 abierto para arquitectura predictiva, ciclos, integración y validación. Issue #25 debe reflejar el checkpoint de release.


---

## Addendum — predictive platform checkpoint (15 December 2026)

- Main: `dad9f3d2553083e56550948fe4fcb0a86343d7cf`, PR #108 merged.
- Railway deployment: `737aeb44-6593-4685-8dc8-ec06c0127f88`, SUCCESS, exact main SHA. W42 audit confirms readiness and runtime remains demo; scheduler/forecast commercial disabled.
- PR #92 Sentinel-2 COG, #93 ECMWF three cycles, #95 statistical calibrators, #106 governance and #108 ERHIN exact-match route merged.
- ECMWF probe: 3 distinct cycles (2026-12-14 18Z, 2026-12-15 00Z, 2026-12-15 06Z), 9 GRIB2, 6-hour spacing; technical download gate passed, no skill validation.
- Sentinel-2: 3 real scenes from one tile; two cloudy; licensing/metadata and independent validation remain open.
- ERHIN: 44 records/22 sites/2 dates; 38 MEASURED, 6 UNREAD; no coordinates in table. GIS probe ROBOTS_UNVERIFIED, 0 GML, 0 matches.
- SAIH: N003 Canal Roya and N004 Bachimaña public station pages expose snow depth and SWE with UTM coordinates; full series retrieval and QC pending.
- CLMS: SWE V1/V2 5 km, FSC 20 m and snow-state 60 m products identified; raster ingestion pending.
- Current engine remains experimental single-layer and uncalibrated. The multilayer mass/energy model is designed in docs/PREDICTIVE_MODEL_CALIBRATION.md and tracked in issue #109.
- Product positioning: predictive platform MVP implementation/preoperational, not a live operational snow forecast. Do not claim per-piste snow depth, calibrated accuracy, opening decisions or safety readiness.


### CI post-merge finalizado
- Run #49578366602: COMPLETED / SUCCESS, 8/8 jobs.
- Browser E2E, tests, PostgreSQL, PostGIS, governance, W42 audit y commercial-package SUCCESS; ECMWF live probe SKIPPED por evento push.
- Railway deployment `737aeb44-6593-4685-8dc8-ec06c0127f88` SUCCESS para el mismo main SHA.
