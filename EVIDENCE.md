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


## MULTISOURCE-FREE — ejecución técnica inicial (19-12-2026)

- Rama aislada: `feature/multisource-free-20261219`, creada desde main `280ce77601d9e4aaab37ad70ed7f040da4445abc`.
- `SOURCES.md` reemplazado por un registro de variable, cobertura, refresh, licencia, atribución, fallback y estado comercial para AEMET, ECMWF, ERA5-Land, CERRA, CLMS, MITECO ERHIN, CHE-SAIH, Aramón y Open-Meteo.
- Añadido `backend/app/weather_provider.py`: protocolo `WeatherProvider` con `current`, `forecast`, `historical`, `snow`; adaptadores AEMET, ECMWF, ERA5-Land, CERRA, CLMS, ERHIN, CHE-SAIH, Aramón y Open-Meteo Free; prioridad por variable; procedencia (fuente, timestamp, clase de dato, licencia, atribución), fallback marcado y `null`/«no disponible» al agotarse proveedores.
- Añadido `backend/tests/test_weather_provider.py`: pruebas de fallback, bloqueo comercial y ausencia como `null`, pendientes de ejecución.
- Añadido `backend/tests/test_commercial_weather_gate.py`; `weather.py` ahora falla cerrado ante modo Open-Meteo Free cuando `PILOT_COMMERCIAL_MODE=true`.
- Adaptadores AEMET y ECMWF llaman a conectores ya presentes. ERA5-Land/CERRA exponen el límite de adquisición no conectada; CLMS reconoce licencia comercial pero no afirma raster/QA conectado; ERHIN campaña, CHE-SAIH y Aramón quedan bloqueados por licencia/derechos no acreditados.
- **No está probado:** ejecución de tests, health check upstream, fallback real entre feeds, ingesta histórica, raster CLMS, PDF, capturas, latencia o funcionamiento del motor de predicción con la interfaz nueva.
- **No se ha afirmado integración end-to-end:** `weather_provider.py` aún no sustituye el flujo de `main.py`/motor; la aplicación existente conserva su ruta legacy. La integración con el motor requiere normalizadores validados por variable/unidad/clase temporal.
- **No se ha eliminado físicamente** el código legacy de Open-Meteo del repositorio; se bloquea el endpoint Free en modo comercial. El build comercial no puede certificarse hasta retirar/aislar esa ruta y ejecutar CI/build.
- No se ha tocado Railway, producción, base de datos, variables ni dominio. No se han ejecutado workflows/CI para preservar el presupuesto 0,00 €.
- Commits de la rama: SOURCES `b0afeda89f702b24761f0560bf03270647dafa19`; provider `d3a0788a8df654863aa4445948dcdc13034c2b34`; tests fallback `9ca1fae7507fbce8371d91b30a297502b7b8d40a`; gate Open-Meteo `b3358f1cd1417780f784293c9489f6dc6de324d1`; test gate `c7f91ea7cba57c73b859eb96dd5aaa6366429789`.
