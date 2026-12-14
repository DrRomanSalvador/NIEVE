# ADR-S9J-001 — criterios de aceptación UI, evidencia visual y bloqueos del propietario

- Estado: ACCEPTED_FOR_AUTOMATED_GATES / PARTIALLY_BLOCKED_OWNER
- Fecha: 2026-12-14
- Subtarea: S9j
- Rama: `feat/s9j-acceptance-e2e-audit`

## Decisiones de verificación

1. Playwright ejecutará tres motores (`chromium`, `firefox`, `webkit`) y tres clases de viewport (390×844, 768×1024, 1440×900), nueve proyectos en total.
2. Los recorridos automatizados cubren:
   - «¿qué reviso hoy?» con objetivo de menos de 60 segundos;
   - «¿por qué esta pista?» con factores y fuente visibles;
   - pérdida de conexión;
   - geometría ausente;
   - estado inicial sintético sin magnitudes absolutas;
   - sector de 22 pistas en móvil, con control de desbordamiento horizontal.
3. Axe ejecuta WCAG 2.0/2.1 A/AA y falla ante cualquier violación de impacto serious o critical.
4. CI genera un informe Lighthouse JSON sobre la demo local y lo publica como artefacto.
5. Los guards `claim_lint.py` y `provenance_lint.py` siguen siendo gates obligatorios del job governance.
6. Las capturas before/after se escriben en `artifacts/s9j/<project>/`; se publican junto al reporte Playwright.

## Bloqueos del propietario

### Visual regression baseline — BLOCKED_OWNER

Las capturas de CI permiten inspección, pero no existe baseline visual aprobada ni tolerancia de diferencias por viewport/motor. No se debe convertir una captura generada automáticamente en golden baseline sin aprobación del propietario. La matriz UI-TRACE marca expresamente las capturas anteriores ausentes. Para cerrar este punto, el propietario debe aprobar una baseline versionada por motor/viewport y una política de tolerancia.

### Internacionalización completa — BLOCKED_OWNER

La localización actual no cubre toda la interfaz: se ha localizado parte de la presentación de dificultad es/en/fr, pero la mayoría de los textos está en español. Para no inventar terminología de operación de pistas, queda pendiente aprobación del propietario de:
- idiomas de producto que deben soportarse;
- glosario operativo y técnico;
- traducciones completas de navegación, filtros, alertas, estados de error, procedencia y avisos;
- revisión de traducción y prueba de cambio de idioma.

No se declara i18n completa hasta que exista selector/negociación de idioma coherente y pruebas de todos los textos visibles.

### Independencia de red en tiempo de ejecución — BLOCKED_OWNER / S9b

La aplicación sigue dependiendo de recursos externos de cartografía/librería y de endpoints meteorológicos/geoespaciales. Los tests S9j bloquean la red externa para sus fixtures, pero eso no elimina las dependencias de producción. S9b debe resolver empaquetado local, licencias y derechos de caché antes de declarar funcionamiento offline.

## Revisión adversarial

| Prueba adversarial | Hallazgo | Estado |
|---|---|---|
| Encontrar cifra sin anclaje | El catálogo declara 147 registros nominales; 101 Formigal y 46 Panticosa. El 222 no tiene artefacto ni definición rastreable y no se presenta como cifra del producto. | VERIFICADO en ADR-S9I-001; 222 AUSENTE / NO VERIFICADO. |
| Alarma de largo plazo con lenguaje de certeza | El componente de alerta distingue 7/14 días como «Tendencia · previsión de largo plazo con poca fiabilidad». La probabilidad continúa siendo un valor modelado; no equivale a estado operativo. | VERIFICACIÓN DE COPY EN CÓDIGO; regresión visual pendiente. |
| Dato sin procedencia | La UI muestra fuente/frescura meteorológica, procedencia de snapshot y fuente/hora de factores. Si falta fuente, utiliza «Fuente no identificada» o «no disponible». No se certifica que todo campo del producto tenga procedencia individual. | PARCIAL; requiere revisión campo a campo. |
| Texto que insinúe apertura/cierre | El sistema declara que el estado operativo es desconocido y que no existe feed oficial de apertura. No debe inferirse apertura de continuidad o riesgo modelado. | VERIFICADO en avisos y metadatos; prueba de claim-lint en CI. |
| Dependencia de red en runtime | Leaflet CDN/fallback y fuentes externas de cartografía/proveedor siguen siendo dependencias; los tests offline solo aíslan los fixtures. | BLOCKED_OWNER / S9b. |

## Gate B2 — definición pendiente del propietario

La especificación de esta sesión exige «B2», pero no define su significado, criterios, evidencia ni herramienta. La búsqueda en los artefactos versionados consultados no localizó una definición. No se asigna una semántica por conjetura. Estado: BLOCKED_OWNER hasta que el propietario aporte la definición verificable del gate B2.

## Condición de cierre S9j

S9j solo puede declararse DONE cuando:
- el run pull_request del HEAD final termina verde en los nueve proyectos;
- no hay violaciones axe serious/critical;
- el artefacto Lighthouse se genera y se inspecciona;
- claim-lint y provenance-lint pasan;
- cada fila D1–D15 de `docs/audits/UI-TRACE.md` queda VERIFICADA o BLOCKED_OWNER con ADR;
- el propietario aprueba baseline visual e i18n o acepta formalmente sus bloqueos documentados.

La existencia de tests/capturas no se interpreta como validación física del modelo, exactitud de cartografía o certificación operativa.
