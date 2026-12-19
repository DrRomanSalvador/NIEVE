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
- El endpoint gratuito alojado de Open-Meteo (`api.open-meteo.com` y APIs gratuitas equivalentes) solo admite uso no comercial. La licencia CC BY 4.0 de los datos no sustituye los términos de acceso al servicio. Los productos comerciales, la actividad promocional y las operaciones empresariales requieren suscripción comercial, clave y endpoint `customer-api.open-meteo.com`, o una fuente alternativa con derechos comerciales comprobados.
- `DATA_MODE=public` identifica una ruta técnica con fuentes públicas; no implica licencia comercial. En la producción observada el 17-12-2026: `forecast_mode=public`, `commercial_forecast_configured=false`, `INGESTION_SCHEDULER_ENABLED=true` y `PERSISTENCE_AUTO_INIT=false`. Ese despliegue no está habilitado para uso comercial basado en el endpoint gratuito de Open-Meteo.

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
- Estado efectivo observado el 17-12-2026: `INGESTION_SCHEDULER_ENABLED=true`; la ingesta pública se ejecuta y persiste snapshots en PostgreSQL. No inferir de ello disponibilidad de fuentes privadas, validación científica ni permiso comercial del proveedor. Cualquier uso comercial queda sujeto a la licencia de cada fuente.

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
- Estado observado 17-12-2026: `ECMWF_OPEN_DATA_ENABLED=true`, pero `/api/ingestion/status` informa `DEGRADED` y `NWP_SCHEMA_MISSING`; las descargas ECMWF no están persistidas. `database/migrations/20261215_001_nwp_forecasts.sql` requiere backup privado y restore de prueba antes de su aplicación. No habilitar escrituras NWP en producción antes de ese control. PR #137 está fusionada y desplegada en SHA `e63bca2`: el runner descubre prefijos numéricos de cualquier longitud, `verify_schema` exige las tablas NWP y `continuous_store._ensure_schema()` solo comprueba la existencia de la tabla, sin DDL. La auditoría estática cubre los 43 módulos `backend/app`; el único DDL restante en la aplicación está en `db.py` bajo `PERSISTENCE_AUTO_INIT=true`, además del runner explícito `migrate.py`.
- No inspeccionar filas históricas ni ejecutar SQL de producción sin una autorización y un procedimiento explícitos.

## T12 — Acciones finales del propietario

- Máximo seis acciones; usar `docs/OWNER_ACTIONS.md`.
- No solicitar secretos por chat.
- Las acciones técnicas incluyen comandos exactos; las jurídicas/comerciales identifican la decisión pendiente sin inventar datos.

## Regla de reducción de alcance

Tras dos fallos de una función nueva, se desactiva por defecto y se marca NO INCLUIDA. No se abre un tercer ciclo de implementación sin nueva evidencia. Accesibilidad, honestidad de claims y procedencia se corrigen siempre. La infraestructura que dependa de credenciales o de una acción del propietario se mantiene separada.

## T13 — Validación científica del predictor de nieve

T13 es independiente de los gates de despliegue y de NieveOps. Su PASS es obligatorio antes de afirmar que NIEVE ofrece un predictor de nieve validado o activar un forecast operativo.

- **DESIGNED:** contrato de variables, escalas, fuentes, QC, baselines y splits versionado.
- **IMPLEMENTED:** conectores/procesadores con pruebas unitarias e integración; fixtures identificados como sintéticos.
- **DATA_READY:** manifiestos de datos reales con checksum, licencia, UTC, unidades, CRS/datum, QC, soporte espacial y cobertura; forecasts y observaciones compatibles por variable/tiempo/lugar.
- **PRECALIBRATION_BACKTESTED:** comparación idéntica en muestras contra persistencia, climatología, NWP sin calibrar y baseline NIEVE; temporal y espacial bloqueados; sin leakage; N, missingness, cobertura e intervalos de confianza por bloques.
- **CALIBRATED:** parámetros físicos y corrección residual ajustados solo en train/validation; balance conservativo de masa/energía y trazabilidad de parámetros.
- **SEALED_OOS_EVALUATED:** test externo congelado antes del ajuste, ejecutado una vez; resultados separados por resort, estación, variable, horizonte y soporte.
- **VALIDATED_FOR_SCOPE:** mejora demostrada frente a referencias en el alcance que cubren los datos; Panticosa requiere evaluación propia. Si no hay observaciones suficientes, el resultado es NOT EVALUABLE, no PASS.

No contar GRIB2, miembros ENS, parámetros ni lead times como ciclos ECMWF independientes: independencia de ciclo = inicialización (fecha + hora UTC). El archivo Open Data es rodante; hindcast histórico requiere forecasts archivados autorizados. No usar análisis/reanálisis como sustituto de forecasts emitidos.

No intercambiar espesor, SWE y FSC. No convertir inventarios GIS en observaciones; no convertir satélite de cobertura en espesor; no convertir estaciones cercanas en observaciones por pista. Ningún dato sintético participa en gates científicos.

**Estado al 15-12-2026:** IMPLEMENTED=PARTIAL; DATA_READY=NO; PRECALIBRATION_BACKTESTED=NO; CALIBRATED=NO; SEALED_OOS_EVALUATED=NO; VALIDATED_FOR_SCOPE=NO. Evidencia completa: [SCIENTIFIC_GATE_STATUS_2026-12-15.md](SCIENTIFIC_GATE_STATUS_2026-12-15.md) e issue #115.
## Estado de release

`SELLABLE_TODAY` para el alcance de demostración/implantación NieveOps exige T1–T5 y T7–T12 verificados, con T6 explícitamente excluido. Esta etiqueta no autoriza afirmar que el predictor de nieve está validado. Para comercializar un forecast de nieve como producto validado o activarlo en operación, T13 debe alcanzar `VALIDATED_FOR_SCOPE` para cada variable, horizonte y resort ofertados. Si falla cualquier gate técnico, el estado será `SELLABLE_PENDING_OWNER` solo cuando el bloqueo requiera realmente una decisión/credencial/dato externo; en otro caso se corrige antes de release.
