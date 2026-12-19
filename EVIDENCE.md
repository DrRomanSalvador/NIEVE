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
