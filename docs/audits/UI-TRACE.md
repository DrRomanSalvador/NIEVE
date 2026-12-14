# UI-TRACE — matriz de evidencia D1–D15

Fecha de corte: 2026-12-14.
Alcance de esta matriz: PR #39 (S9b–S9h), PR #40 (S9i) y PR #41 (S9j, esta rama).
Los enlaces de CI son evidencia de ejecución; una captura no se considera prueba de exactitud física ni de cobertura operativa.

| ID | Cambio / PR | Prueba automatizada o evidencia | Captura antes | Captura después | Estado |
|---|---|---|---|---|---|
| D1 | Mapa / PR #39, S9b | `frontend/e2e/visor.spec.js`: Leaflet, fuente OSM, mapa y geometría ausente. | AUSENTE / NO VERIFICADO | Run #1032 artifact `nieve-browser-e2e`: `artifacts/visor-provenance.png` | BLOCKED_OWNER: baseline offline/licencias y captura comparativa anterior pendientes en ADR-S9J-001; S9b sigue incompleta. |
| D2 | Anclaje y cifras / PR #39, S9c–S9d | `frontend/e2e/visor.spec.js`: estado sintético oculta absolutos; estado anclado muestra fuente/fecha. | AUSENTE / NO VERIFICADO | Run #1032 artifact `nieve-browser-e2e`: `artifacts/visor-provenance.png` | PARCIAL: adaptadores y W6 S9d no ejecutados. |
| D3 | Saturación / PR #39, S9a + S9f | `docs/reports/S9A_DISTRIBUTION_COMPARISON.md`; ADR-S9F-001. | AUSENTE: no existe baseline | No aplica: no hay dataset válido | BLOCKED_OWNER: recuperar artefacto original o aportar dataset no productivo versionado. |
| D4 | Un solo punto / PR #39, S9e | Tests del módulo `backend/app/downscale.py`; UI explica bloqueo por cota no verificada. | AUSENTE / NO VERIFICADO | Run #1032 artifact `nieve-browser-e2e`: `artifacts/visor-provenance.png` | PARCIAL: integración con motor y cotas de pista verificadas bloqueadas por propietario. |
| D5 | Cobertura / PR #40, S9i | `frontend/e2e/coverage.spec.js`: dos estaciones, faltantes y endpoint no disponible. | AUSENTE / NO VERIFICADO | PR #41: `artifacts/s9j/*/coverage-panel-after.png` (si CI termina correctamente). | PARCIAL: 147 registros nominales; integridad frente al inventario oficial BLOCKED_OWNER en ADR-S9I-001. |
| D6 | Qué revisar hoy / PR #39, S9f | `frontend/e2e/s9j-acceptance.spec.js`: contenido visible en menos de 60 s. | Captura de estado inicial en test S9j. | Captura posterior en test S9j. | PENDIENTE CI pull_request. |
| D7 | Explicabilidad / PR #39, S9f | `frontend/e2e/s9j-acceptance.spec.js`: factores, fuente y cota no verificada. | Captura de estado inicial en test S9j. | Captura posterior en test S9j. | PENDIENTE CI pull_request. |
| D8 | Jerga / PR #39, S9g | Glosario y tooltips implementados; revisión de copy en PR #39. | AUSENTE / NO VERIFICADO | Run #1032 artifact `nieve-browser-e2e`: `artifacts/visor-provenance.png` | PARCIAL: no existe prueba automatizada completa de comprensión/terminología. |
| D9 | Marcas de tiempo / PR #39, S9g | `frontend/e2e/visor.spec.js`: primer instante de previsión ISO/UTC y hora local. | AUSENTE / NO VERIFICADO | Run #1032 artifact `nieve-browser-e2e`: `artifacts/visor-provenance.png` | VERIFICACIÓN DE UI PARCIAL. |
| D10 | Fase 5/FIXTURE / PR #39, S9h | `frontend/e2e/visor.spec.js`: carga y retirada de fixture, aviso no verificado. | AUSENTE / NO VERIFICADO | Run #1032 artifact `nieve-browser-e2e`: `artifacts/visor-provenance.png` | VERIFICACIÓN DE UI PARCIAL. |
| D11 | Tarjetas técnicas / PR #39, S9h | `frontend/e2e/visor.spec.js`: capas, procedencia y detalles técnicos. | AUSENTE / NO VERIFICADO | Run #1032 artifact `nieve-browser-e2e`: `artifacts/visor-provenance.png` | VERIFICACIÓN DE UI PARCIAL. |
| D12 | Idioma / PR #39, S9g | Localización es/en/fr de dificultad; el resto de la interfaz permanece mayoritariamente en español. | AUSENTE / NO VERIFICADO | Captura pendiente de una interfaz íntegramente localizada. | BLOCKED_OWNER: aprobar alcance, glosario y traducciones completas; ADR-S9J-001. |
| D13 | Estructura/móvil / PR #39, S9h + PR #41, S9j | Playwright 3 viewports × 3 motores; caso 22 pistas en proyectos móviles. | Captura inicial del caso en test S9j. | Captura final del caso en test S9j. | PENDIENTE CI pull_request; no afirmar ausencia de overflow hasta resultado. |
| D14 | Marca / PR #39, S9g | `config/brand.yaml` y aserción de heading NIEVE en `frontend/e2e/visor.spec.js`. | AUSENTE / NO VERIFICADO | Run #1032 artifact `nieve-browser-e2e`: `artifacts/visor-provenance.png` | VERIFICACIÓN DE UI PARCIAL. |
| D15 | IDs técnicos / PR #39, S9g | `frontend/e2e/visor.spec.js`: snapshot_id, capture_id y SHA visibles en detalles. | AUSENTE / NO VERIFICADO | Run #1032 artifact `nieve-browser-e2e`: `artifacts/visor-provenance.png` | VERIFICACIÓN DE UI PARCIAL. |

## Artefactos

- S9b–S9h: GitHub Actions run #1032, ID `49256614517`, HEAD `9279f049b8a65edd38cda1cc2bc391a79aadbcdc`; artifact de navegador `nieve-browser-e2e`, artifact ID `16735507531`.
- S9i: PR #40; test de cobertura aislado de endpoints externos. El run #1033 fue lanzado sobre un HEAD anterior al último ajuste; no sirve para certificar el HEAD actual.
- S9j: los nombres de capturas definidos por los tests se publicarán en el artifact `nieve-browser-e2e` del run pull_request que ejecute este HEAD. No se declaran como existentes antes de que el artifact se genere.

## Lectura correcta

- AUSENTE / NO VERIFICADO no significa aprobado.
- Captura después demuestra el estado visual de esa ejecución; no demuestra regresión visual sin una baseline aprobada.
- La ausencia de una captura antes se mantiene explícita; no se sustituye por una captura posterior ni por una descripción.
- S9 DONE requiere cada fila VERIFICADA o BLOCKED_OWNER con ADR asociada.
