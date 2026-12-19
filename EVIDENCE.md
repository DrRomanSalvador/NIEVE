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
- Código añadido en PR #188: parser AEMET diario, ingesta continua en PostgreSQL, estado de dos estaciones, vista frontend y exportaciones CSV/PDF con procedencia. Todo está pendiente de CI y no está desplegado en producción.\n- Capturas de UI, logs de ingesta de producción, descargas/reaperturas de PDF/CSV, prueba de email y diez comprobaciones oficiales: **no generadas/no ejecutadas**. No se inventan.

La consulta de documentación y páginas públicas demuestra condiciones de licencia y disponibilidad de páginas, no que un conector haya ejecutado una ingesta o que el panel de producción haya sido actualizado.

- PR #189 añade parser de resúmenes diarios AEMET (últimos 7 días) y los incorpora al panel, CSV y PDF. La ejecución real del conector sigue pendiente de verificación del endpoint de producción.


## Railway production configuration — 19-12-2026

- Railway project `tranquil-wholeness`, production service `NIEVE`; deployment of commit `280ce77601d9e4aaab37ad70ed7f040da4445abc` reached SUCCESS.
- `PILOT_COMMERCIAL_MODE=true` set in production variables and a redeploy was run so the application process loads it.
- `INGESTION_SCHEDULER_ENABLED=true` is set; the production readiness audit reported scheduler enabled.
- Runtime logs showed repeated ECMWF GRIB downloads of approximately 51.4 MB each. To preserve the zero-cost/resource gate, `ECMWF_OPEN_DATA_ENABLED=false` and `PILOT_ECMWF_ENABLED=false` were set in production, followed by redeploy. ECMWF is licensed but disabled until explicitly opted in and persistence/usefulness is justified. No billing action was taken; the log evidence is network traffic, not a monetary invoice.
- This does not yet prove AEMET records have been ingested successfully; the production read-only probe for the LIVE-ARAMON endpoint is being added to the main-push audit in PR #189.
