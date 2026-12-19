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


## Corrección de build comercial — rama fix/commercial-source-gates-20261219

- Se cambia el guard de ingest_weather: en PILOT_COMMERCIAL_MODE=true retorna DISABLED antes de importar el cliente heredado de Open-Meteo. Se deshabilitan tanto Free como Customer API por la política de coste 0,00 €.
- Se actualiza la prueba de ingesta para comprobar que la ruta comercial no ejecuta el adaptador Open-Meteo.
- Se reemplaza SOURCES.md por una matriz explícita de variables, cobertura, refresh, licencia, uso comercial, atribución y fallback. Las series ERHIN y CHE-SAIH permanecen condicionales; Aramón no autorizado; CLMS y productos CDS identificados como reutilizables comercialmente bajo sus términos.
- Esta rama no modifica producción. La eliminación física de todo código legado Open-Meteo del repositorio no se declara: se ha cerrado su ejecución en el ciclo comercial, pero el módulo permanece para entornos no comerciales/legacy.
- Pendiente: CI, ejecución live AEMET, histórico 7 días, alertas, email, CLMS/ERA5/CERRA adaptadores operativos y pruebas de latencia/cobertura.


- Se incorpora adaptador AEMET de resúmenes diarios móviles de 7 días para 9445L y 9451F, parser con valores ausentes como null, endpoint de piloto, y representación en panel/CSV/PDF. El parser tiene prueba de fixture; descarga live y cobertura de ambos sitios siguen pendientes de ejecución.
