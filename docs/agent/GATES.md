# Release gates — RC1-HOY v11

## Regla de aceptación

Cada T1–T12 se marca PASS únicamente con evidencia del SHA exacto y del artefacto correspondiente. Un deployment ONLINE no sustituye un GET funcional de readiness ni las pruebas E2E. No se inventan cifras ni se extrapolan resultados de otra revisión.

## T1 — CI de release

- PR dirigida a main.
- CI completa sobre el SHA exacto de la PR.
- Siete jobs obligatorios: test, postgres-integration, postgis-schema-integration, governance, w42-audit, commercial-package y browser-e2e.
- Cero jobs pendientes, fallidos o sustituidos por runs de otro SHA.

## T2 — Identidad de build y readiness

- SHA completo de la revisión desplegada visible en el pie de página.
- `GET /api/health` expone `build_sha`.
- `GET /ready` devuelve HTTP 200 y `status=ready`.
- Si no hay SHA válido o readiness no está disponible, la interfaz debe decirlo; nunca mostrar un SHA supuesto.

## T3 — Recorridos Playwright

- «Qué revisar hoy» visible en menos de 60 segundos.
- «Por qué esta pista» muestra factores y procedencia.
- Pérdida de conexión sin simular actualización.
- Geometría ausente sin dibujar posiciones ficticias.
- Estado inicial sintético sin magnitudes absolutas.
- Sector de 22 pistas utilizable en móvil sin desbordamiento horizontal.
- Evidencia capturada en los tres motores y tres viewports configurados.

## T4 — Accesibilidad y responsive

- Axe WCAG 2.0/2.1 A/AA sin violaciones serious o critical.
- Sin overflow horizontal en mobile, tablet o desktop.
- Foco visible, etiquetas de controles y estados accesibles.

## T5 — Honestidad de claims y procedencia

- Prohibidos «predice», «preciso», «validado», «seguro», «garantiza», «mejora decisiones» y «supera a» salvo negación contextual válida.
- No mostrar 100 % ni «≥95 %».
- Estado inicial sintético: no mostrar SWE, espesor ni agua absolutos; solo evolución relativa cuando exista.
- P10–P90 se describe como dispersión, no como intervalo calibrado.
- No convertir ausencia en cero ni confundir previsión con observación.
- Open-Meteo solo se usa con plan comercial, clave y endpoint `customer-api.open-meteo.com`; el endpoint gratuito se rechaza. Sin credenciales comerciales, el modo por defecto es demo sintético y debe quedar etiquetado como tal.

## T6 — Cartografía offline y licencia

- Objetivo original: librería cartográfica local versionada y geometría estática OSM con ODbL, atribución, fecha, fuente y estado `OSM_COMMUNITY`.
- No usar teselas públicas OSM, CDN cartográfica ni Overpass en tiempo de ejecución.
- `ENABLE_GEOPROCESSING_API=false` por defecto; el router geoespacial no se monta salvo activación explícita.
- No generar geometría sintética.
- **Recorte aplicado por la regla de dos fallos:** mapa geográfico y cartografía offline quedan desactivados y NO INCLUIDOS en este MVP. La interfaz solo muestra un esquema por sectores y declara la ausencia de geometría. No se declara T6 como implementación cartográfica completada.

## T7 — Alcance de estaciones

- Formigal es el único ámbito visible en producción.
- Los registros del catálogo no se describen como inventario oficial completo.
- Geometría, longitud y cota individual permanecen no verificadas.
- Panticosa no se incluye mientras no existan cotas individuales verificadas y configuración meteorológica admitida para ese ámbito.
- No mostrar tarjetas de Fase 5, FIXTURE, Sentinel o DEM en la interfaz principal.
- `INGESTION_SCHEDULER_ENABLED=false` por defecto; no hay ingesta automática ni escrituras periódicas en el piloto sombra.

## T8 — Idioma, hora y glosario

- Interfaz del MVP exclusivamente en español; EN/FR desactivados.
- Fechas en Europe/Madrid y edad relativa donde corresponda.
- Identificadores técnicos dentro de detalles colapsados.
- Glosario visible para ROS, P10–P90 y continuidad física modelada.
- Marca visible: NIEVE.

## T9 — Paquete comercial

- Deck de ocho diapositivas en PPTX.
- One-pager de una página en PDF.
- Guía de usuario española en PDF con capturas Playwright de CI identificadas como fixtures.
- Manifest SHA-256 de los entregables.
- README, STATUS, guion de demo, FAQ y borradores jurídicos alineados con el alcance real.
- No publicar precio, entidad contratante ni condiciones no aprobadas.

## T10 — Gobernanza y seguridad

- `claim_lint.py`, `provenance_lint.py`, `check_links.py` y `protected_files_guard.py` pasan.
- `pip-audit` sin vulnerabilidades no aceptadas.
- SBOM CycloneDX e inventario de licencias generados.
- Gitleaks sin secretos detectados.
- Hashes de módulos protegidos, serialización SHA-256 canónica y umbrales ROS_RISK / LOW_PHYSICAL_CONTINUITY intactos.

## T11 — Incidente y persistencia

- `docs/agent/INCIDENT-001.md` permanece en main con ventana histórica, evidencias y límites.
- README explica que `PERSISTENCE_AUTO_INIT=false` es el default del código.
- El valor efectivo de runtime solo se declara si se lee de Railway o de la aplicación desplegada. El GET de health de main push debe exigir persistence.auto_init=false, además de SHA exacto y /ready=ready.
- No inspeccionar filas históricas ni ejecutar SQL de producción sin una autorización y un procedimiento explícitos.

## T12 — Acciones finales del propietario

- Máximo seis acciones; usar `docs/OWNER_ACTIONS.md`.
- No solicitar secretos por chat.
- Las acciones técnicas incluyen comandos exactos; las jurídicas/comerciales identifican la decisión pendiente sin inventar datos.

## Regla de reducción de alcance

Tras dos fallos de una función nueva, se desactiva por defecto y se marca NO INCLUIDA. No se abre un tercer ciclo de implementación sin nueva evidencia. Accesibilidad, honestidad de claims y procedencia se corrigen siempre. La infraestructura que dependa de credenciales o de una acción del propietario se mantiene separada.

## Estado de release

`SELLABLE_TODAY` exige T1–T5 y T7–T12 verificados, con T6 explícitamente excluido conforme a la regla de reducción de alcance. Si falla cualquier gate técnico, el estado será `SELLABLE_PENDING_OWNER` solo cuando el bloqueo requiera realmente una decisión/credencial/dato externo; en otro caso se corrige antes de release.
