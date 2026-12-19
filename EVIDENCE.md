# EVIDENCE — NIEVE pilot readiness

**Corte:** 19-12-2026. Este registro separa evidencia observada, evidencia histórica del repositorio y elementos no disponibles.

## Identidad de código y despliegue

- Repositorio: DrRomanSalvador/NIEVE (privado).
- Rama base observada: main.
- SHA main: 17c2a54250577ce4c570ffcf605c7f262de758ee.
- Árbol Git: 17c2a54250577ce4c570ffcf605c7f262de758ee → tree 3eaa9e617834e633b0ce3c4723bfb64db185e8ef.
- Railway project: tranquil-wholeness; environment production.
- Railway service NIEVE: 0f8b972f-afe8-4598-8159-85d8be65a15f.
- Deployment actual consultado: b8526acd-e08d-4dd8-b2f7-114db4f6f4d5, SUCCESS, creado 2026-12-19 14:59:26 UTC, región SFO, commit 17c2a54250577ce4c570ffcf605c7f262de758ee.
- PostgreSQL y servicio de backup también muestran deployments SUCCESS. Eso no demuestra restauración verificada.

## CI observado

Para el SHA 17c2a54250577ce4c570ffcf605c7f262de758ee, los runs push consultados incluyen:
- workflow tests, run 50502005235, conclusión global failure. Dentro del workflow: jobs test, postgis-schema-integration y w42-audit SUCCESS; postgres-integration SUCCESS; browser-e2e FAILURE en instalación de Playwright porque el runner ubuntu26.04-x64 no está soportado por Playwright 1.57.0; governance FAILURE al intentar subir el artefacto Gitleaks porque se alcanzó la cuota de almacenamiento de artefactos. El log de Gitleaks informa 1 commit escaneado y “no leaks found”; esto no es un escaneo del historial completo.
- workflow mvp.yml, runs 50504091346, 50503977617, 50502834529, 50502004160, conclusión failure.
- workflow free-execution-policy, run 50502005152, conclusión success.
- Status de Railway para el SHA: success.

No se declara CI verde. La suite backend y los jobs de integración citados sí pasaron; la comprobación E2E no se ejecutó por incompatibilidad del runner, y Gitleaks no pudo completar su publicación de artefacto por cuota agotada. El workflow MVP también falla. Deben corregirse/aislarse estos bloqueos y repetirse CI sobre el SHA de release.

## Evidencia de datos y validación

- docs/validation/independent_backtest/artifacts/independent_backtest_report.md: generado 2026-12-17 11:52:25 UTC; resultado NO_EVALUABLE, N=0; sin observaciones, forecast archive ni pares compatibles.
- docs/validation/ERHIN_ANNUAL_BASELINE_BACKTEST_2026-12-15.md: benchmark de acumulación anual ERHIN 2008–2013, no validación del predictor de espesor/ROS.
- Métricas anuales del baseline temporal: N=20, MAE 185,083 cm, RMSE 215,731 cm, sesgo −185,083 cm.
- Baseline espacial: N=60, MAE 184,393 cm, RMSE 220,844 cm, sesgo +6,486 cm.
- Baseline combinado espacio-temporal: N=20, MAE 222,050 cm, RMSE 276,796 cm, sesgo −176,465 cm.
- No hay métricas del predictor NIEVE de profundidad de nieve para el ámbito propuesto; no hay métricas ROS.

## Datos/licencias

- El registro data/SOURCES_REGISTRY.yaml marca el parte histórico Aramón con derechos de reutilización no establecidos.
- El registro marca Open-Meteo Free como no comercial y exige plan/clave para uso comercial.
- ECMWF Open Data subset: CC BY 4.0 y términos ECMWF; el archivo histórico multi-temporada no está acreditado.
- MITECO ERHIN cartografía: uso libre con atribución según página oficial; la geometría no equivale a observaciones de nieve.
- Datos históricos del cliente: no recibidos.

## Capturas y pruebas

- Capturas actuales del dashboard: no adjuntas en este commit.
- PDF de validación generado: no adjunto; el informe Markdown registra el estado y los resultados existentes.
- Tests: código de tests presente; el estado CI exacto de main incluye fallos descritos arriba. No afirmar suite completa PASS.
- Restauración de backup: no ejecutada ni verificada.

## Próxima evidencia exigida

1. CI verde en el SHA de release.
2. Dataset autorizado con manifest y checksum.
3. Backtest reproducible con pares y holdout congelado.
4. Capturas del dashboard configurado.
5. PDF de informe generado desde resultados reales.
6. Prueba de restore en entorno aislado.
7. Revisión de seguridad y legal cerrada.
