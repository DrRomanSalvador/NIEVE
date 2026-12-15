# NivoFusion-Pyrenees (NIEVE)

**Versión de software:** 0.6.1  
**Estado:** prototipo experimental para exploración de escenarios y evaluación en modo sombra.

NivoFusion-Pyrenees combina previsión meteorológica, catálogo sectorial, indicadores físicos modelados y persistencia PostgreSQL/PostGIS. No es un sistema operativo de estación ni un predictor validado de apertura, tránsito, seguridad o peligro de aludes.

## Estado del MVP de evaluación — 14 diciembre 2026

El ámbito de esta entrega es **Formigal**. Panticosa, GIS oficial, cartografía offline propia, geometría GPS oficial no disponible, DEM, Sentinel-1/2 y carga de datos de estación no están incluidos. La interfaz incorpora OpenSnowMap como visor comunitario externo (OSM, ODbL / CC BY-SA), no oficial y no vinculado a las alertas o predicciones; el esquema interno por sectores no representa coordenadas. El producto se ofrece únicamente para evaluación técnica en modo sombra.

El valor por defecto del código es modo de demostración sintética; el valor efectivo de `DATA_MODE` en Railway no está verificado. Open-Meteo solo se activa con una clave de plan comercial y el endpoint `customer-api.open-meteo.com`; el adaptador rechaza el endpoint gratuito. Los datos se atribuyen bajo CC BY 4.0. Referencias oficiales: https://open-meteo.com/en/pricing y https://open-meteo.com/en/terms. El valor efectivo de esas variables en Railway no se declara sin lectura de runtime.

Cuando se activa Open-Meteo comercial, su salida es una previsión y no una observación de estación. El parte público de Aramón tiene alcance sectorial. Los nombres y la dificultad del catálogo no certifican inventario completo; las cotas heredadas son proxies internos no verificados. Los indicadores de continuidad y cribado ROS son modelados, no validados para decisiones operativas.

La guía española, el deck y la ficha de piloto se generan en CI. Las capturas Playwright de la guía son fixtures de interfaz y no datos reales de estación. Los borradores legales y comerciales requieren revisión y cumplimentación antes de aceptar un contrato o cobrar un piloto.

**Readiness de código:** `PERSISTENCE_AUTO_INIT=false` es el valor por defecto de `backend/app/db.py`. El valor efectivo en el proceso Railway no se declara sin lectura de runtime. El último inventario de Railway observado el 14-12-2026 mostró NIEVE y Postgres ONLINE; no sustituye un GET posterior de `/ready`.

El scheduler de ingesta queda desactivado por defecto y el router geoespacial no se monta salvo activación explícita; así, el MVP no inicia consultas Overpass/DEM/Sentinel ni escrituras automáticas de Fase 5. El pie de página muestra el SHA de build si Railway proporciona `RAILWAY_GIT_COMMIT_SHA`; si no, indica que el SHA no está verificado.

## Registro histórico de producción — 13 diciembre 2026 (no representa el estado actual), 19:42 UTC

- Deployment Railway 82830110-15aa-41e3-a1af-cfdf9983b496: SUCCESS sobre SHA 469f8dc7c1e076c33e19d5e3cf215c66f2c4540a, región sfo. NIEVE y Postgres aparecen online con 1/1 réplicas. [Repositorio](https://github.com/DrRomanSalvador/NIEVE) · [Readiness GET /ready](https://nieve-production.up.railway.app/ready) · [Health GET /api/health](https://nieve-production.up.railway.app/api/health).
- El entorno informa 0 warnings, 0 criticals y un fallo histórico reciente: 6cbb16ba-b2fa-46ee-9af8-20d10d206f16. No hay trabajo pendiente en el último estado consultado.
- La variable Railway PERSISTENCE_AUTO_INIT no está configurada; el valor por defecto del código es true.
- El job de solo lectura del CI main #505 consultó /api/health, /health y /ready a las 19:41:40 UTC. Los tres devolvieron HTTP 200; /ready indicó ready, schema_ready=true, missing_tables=[] y PostGIS 3.7.0.
- Esas consultas ocurrieron mientras el nuevo deployment aún estaba BUILDING, antes de que Railway informara SUCCESS a las 19:42:03 UTC. No se han repetido los GET después de completarse el nuevo deployment.
- No se ha ejecutado la migración versionada en producción, ni backup/restore, ni escrituras de prueba. El deployment fue automático tras el merge; no hubo despliegue manual.
- La readiness técnica no acredita integridad científica, completitud de datos ni validación del modelo.

## Capacidades disponibles

- API FastAPI para salud, readiness, catálogo, predicciones, alertas y estado de persistencia.
- Cinco horizontes discretos: 24 h, 48 h, 72 h, 7 días y 14 días.
- Indicadores modelados de continuidad física y cribado ROS.
- Identidad canónica SHA-256 de snapshots meteorológicos y registro separado de capturas.
- Visor web con procedencia y clasificación de datos.

## Límites de evidencia

- No hay backtest científico externo con observaciones independientes, partición temporal y métricas acordadas.
- No hay calibración independiente de espesor, densidad o continuidad por pista.
- No hay cobertura GPS validada de todas las pistas.
- No hay DEM integrado ni productos Sentinel-1/2 descargados, procesados y validados.
- No hay feed oficial de apertura/cierre conectado.
- Los cuantiles del ensemble no son intervalos predictivos calibrados.
- Los datos sintéticos del modo demo no son observaciones de estación.

## Persistencia y readiness

`GET /ready` es una sonda de solo lectura: HTTP 200 únicamente cuando PostGIS y el esquema requerido están disponibles; HTTP 503 si la conexión, PostGIS o el esquema no están listos. No debe ejecutar DDL ni DML.

`PERSISTENCE_AUTO_INIT=false` es el valor por defecto del código en main (`31de15e0a238146341da359701b78c1def15b0e6`). En ese modo, la API solo inspecciona el esquema existente y falla cerrado con HTTP 503 antes de simular si falta. Con el esquema listo, la persistencia normal continúa. `true` habilita el comportamiento histórico de inicialización lazy, que puede ejecutar DDL y sembrar catálogo durante una petición.

El valor efectivo de `PERSISTENCE_AUTO_INIT` en Railway production no se ha verificado en esta revisión; el default del repositorio no demuestra el valor del proceso desplegado. Los eventos y lecturas del 13 de diciembre documentados arriba son históricos y no deben extrapolarse al runtime actual. Cualquier cambio de configuración de producción sigue sujeto a autorización independiente.

La migración versionada está preparada en `backend/app/migrate.py` y `.github/workflows/production-migrate.yml`. No se ha ejecutado en producción. La ejecución exige backup, restauración y ensayo aislado, G0 válido y aprobación del environment de GitHub.

## Demo local desde clon limpio

Requisitos: Docker Engine, Docker Compose v2 y Python 3.

~~~bash
git clone https://github.com/DrRomanSalvador/NIEVE.git
cd NIEVE
./scripts/demo.sh
~~~

El comando levanta la pila local, mide el tiempo hasta readiness y deja el visor disponible en `http://localhost:8000`. Usa datos meteorológicos sintéticos y una base PostGIS local. La demo establece `PERSISTENCE_AUTO_INIT=false`; el esquema local se crea por el SQL de inicialización de Compose.

Para detener y eliminar el volumen de demo:

~~~bash
docker compose -p nieve-demo down -v
~~~

## Paquete comercial reproducible

CI genera un deck PPTX de ocho diapositivas y un one-pager PDF de una página, y los publica como artefacto. El FAQ, acuerdo de piloto y guion de demo son borradores técnicos/comerciales; el acuerdo y el disclaimer requieren revisión jurídica.

## Pruebas y gobernanza

CI ejecuta pytest, integración PostgreSQL/PostGIS, Playwright, demo desde clon limpio, generación del paquete comercial, claim-lint, provenance-lint, guardia de ficheros protegidos, secret scan, pip-audit, SBOM, inventario de licencias y comprobación de enlaces.

## Uso previsto

Exploración de escenarios y evaluación en modo sombra. No usar las salidas para apertura/cierre, seguridad, rescate, gestión de remontes ni decisiones de explotación.

## Local startup and schema migrations

The application defaults to `PERSISTENCE_AUTO_INIT=false`. The API process does not create or seed the application schema. In Docker Compose, the PostgreSQL service initializes a new development volume from the checked-in `database/init.sql`; the one-shot `migrate` service then runs `python -m app.migrate apply` before the API container starts. The API depends on successful completion of that migration service.

For an existing database, run from the repository root with `PYTHONPATH=backend` after a verified backup and isolated restore:
- Read-only plan: `PYTHONPATH=backend python -m app.migrate --dry-run`
- Read-only schema check: `PYTHONPATH=backend python -m app.migrate --verify`
- Apply: set `MIGRATE_CONFIRM=I_HAVE_A_BACKUP` and run `PYTHONPATH=backend python -m app.migrate apply`.

Do not use the development Compose initialization flow against production. Production adoption follows the separately approved backup, isolated-restore, read-only verification and migration workflow.


## Herramientas ejecutivas P0 — 15 diciembre 2026

La sección P0 añade registro de escenarios hipotéticos, libro de decisiones local, exportación JSON/CSV y consulta acotada de evidencia con abstención. No es un motor de simulación nivológica ni un ledger multiusuario: los registros permanecen en el navegador y no se sincronizan con el servidor. Consulta [la guía P0](docs/P0_EXECUTIVE_TOOLS.md) y el [registro de fuentes/licencias](docs/P0_SOURCE_REGISTER.md). El mapa geográfico y las geometrías oficiales siguen fuera de RC1.
