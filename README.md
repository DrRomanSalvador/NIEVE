# NivoFusion-Pyrenees (NIEVE)

**Versión de software:** 0.6.1  
**Estado comercial:** piloto técnico de evaluación de fuentes públicas y procedencia, en modo sombra.  
**Estado científico:** experimental; sin validación independiente para uso operativo.

NIEVE combina un visor web/API, consulta de fuentes públicas, trazabilidad de datos y herramientas ejecutivas de exploración. No es un sistema de explotación de estaciones ni un predictor validado de apertura, tránsito, seguridad o peligro de aludes.

## Oferta comercial disponible — 15 diciembre 2026

El producto puede contratarse como **piloto técnico de evaluación de datos**, con duración orientativa de 4–8 semanas y presupuesto individual tras delimitar el alcance. Entrega inventario de fuentes, consulta de productos recuperables, procedencia, cobertura, frescura, ausencias, discrepancias e informe final.

El piloto no se vende como predicción nivológica validada. Los entregables, precio, impuestos, calendario y obligaciones deben fijarse en una propuesta y acuerdo específicos. El borrador contractual y el aviso funcional requieren cumplimentación y revisión jurídica antes de firma o cobro.

## Dos capas distintas

### P0 — herramientas ejecutivas y motor experimental

- Escenarios hipotéticos introducidos por el usuario.
- Libro local de decisiones y exportación JSON/CSV.
- Consulta determinista y acotada de evidencia.
- Motor de escenarios con cinco horizontes discretos: 24 h, 48 h, 72 h, 7 días y 14 días.

El motor/modelado P0 está limitado a **Formigal**. El modo por defecto del código es DEMO sintético. Las salidas de continuidad y cribado ROS son modeladas y no están calibradas para decisiones operativas. El libro de decisiones se almacena en el navegador; no es multiusuario ni se sincroniza con PostgreSQL.

Open-Meteo solo se puede utilizar en una prestación de pago con plan comercial, clave y endpoint comerciales autorizados. Es una previsión meteorológica, no una observación de estación. El endpoint gratuito no se utiliza para servicios de pago. La configuración efectiva de Railway no se declara sin lectura de runtime.

### P1 — consulta de fuentes públicas

El visor incorpora un panel de fuentes y herramientas de consulta/descubrimiento para AEMET, archivos públicos de nieve, MITECO/ERHIN, SAIH Ebro, Copernicus CLMS, ICEARAGON/IGEAR y CNIG/IGN. Las capacidades difieren por fuente: consulta directa, payload bruto, catálogo, histórico o ráster. No todas son series normalizadas ni feeds continuos.

La cobertura P1 puede abarcar Formigal, Panticosa y la cuenca del Gállego según el proveedor. Esto no amplía automáticamente el ámbito del motor P0 ni crea predicciones por pista. Cada resultado conserva su procedencia, escala, estado y límites.

El adaptador ECMWF IFS/AIFS se integró en main mediante PR #81. Es opt-in y no se conecta al motor P0. La evidencia disponible cubre un solo ciclo distinto; la activación exige tres ciclos distintos, revisión de valores y esquema en staging. La bandera ECMWF_OPEN_DATA_ENABLED tiene default false y no aparece en el inventario de variables compartidas de Railway. No hay migración NWP aplicada en producción; no presentar ECMWF como feed activo del piloto.

## Límites científicos y operativos

- No hay backtest científico externo con observaciones independientes, partición temporal y métricas acordadas.
- No hay calibración independiente por pista de espesor, densidad, continuidad o estabilidad.
- No hay geometría GPS oficial y validada por pista ni feed oficial de apertura/cierre.
- Un MDT representa terreno desnudo; una clasificación satelital no mide espesor; una estación o producto de cuenca no representa todas las pistas.
- Los cuantiles del ensemble describen dispersión de simulaciones, no intervalos predictivos calibrados.
- No se evalúa peligro de aludes ni seguridad de explotación.

**No usar las salidas para abrir/cerrar pistas o remontes, autorizar actividades, rescate, seguridad ni decisiones de explotación.**

## Fuentes y licencias

Acceso público no equivale a derecho comercial. Cada fuente se habilita tras revisar licencia del dato, términos de API, atribución, redistribución, cuotas y uso comercial. El parte de Aramón requiere revisión de derechos antes de su reutilización comercial. Los datos del cliente requieren autorización y metadatos de fecha, unidad, método y alcance.

## Estado de producción observado — 15 diciembre 2026

[VERIFICADO] Railway informa NIEVE y PostgreSQL ONLINE, una réplica cada uno, sin fallos recientes ni avisos activos. Deployment NIEVE: SUCCESS, ID ccce1e16-d551-46c5-9f94-b4c7f1b1ae69, commit b5393e045d04d5d6d3b79437fa36fc49b0f18e9f, región SFO.

[VERIFICADO] El job w42-audit de CI main #1543 ejecutó GET de solo lectura a /api/health, /ready y /api/metadata después del deployment y confirmó build_sha=b5393e045d04d5d6d3b79437fa36fc49b0f18e9f, /ready=ready, PERSISTENCE_AUTO_INIT=false, DATA_MODE=demo, INGESTION_SCHEDULER_ENABLED=false, ENABLE_GEOPROCESSING_API=false y commercial_forecast_configured=false. El job valida el SHA desplegado exacto; no ejecuta escrituras de prueba.

[VERIFICADO] El runtime productivo está en modo demo sintético, con persistencia preparada, scheduler y geoprocesamiento desactivados y sin previsión comercial configurada. La disponibilidad ONLINE de Railway no debe confundirse con un feed meteorológico comercial activo.

## Demo local desde clon limpio

Requisitos: Docker Engine, Docker Compose v2 y Python 3.

```bash
git clone https://github.com/DrRomanSalvador/NIEVE.git
cd NIEVE
./scripts/demo.sh
```

La demo usa datos sintéticos y una base PostGIS local. Para detenerla y eliminar el volumen local:

```bash
docker compose -p nieve-demo down -v
```

## Paquete de entrega

CI genera:
- release/NivoFusion-Pyrenees_Sales_Deck_8_Slides.pptx
- release/NivoFusion-Pyrenees_One_Pager.pdf
- release/NivoFusion-Pyrenees_Guia_Usuario_ES.pdf
- release/BUILD_MANIFEST.txt

Las capturas Playwright de la guía son fixtures de interfaz, no evidencia meteorológica ni nivológica real. Consulta docs/COMMERCIAL_MVP_0.6.1.md, docs/ONE_PAGER_STATION_PILOT.md, docs/TECHNICAL_BUYER_FAQ.md y docs/OWNER_ACTIONS.md.

## Migraciones y persistencia

La aplicación tiene PERSISTENCE_AUTO_INIT=false por defecto. El proceso API no debe crear ni sembrar el esquema en producción. En Docker Compose, el volumen local de desarrollo se inicializa desde database/init.sql y el servicio de migración ejecuta la migración antes de iniciar la API.

Para una base existente, ejecutar desde el repositorio con PYTHONPATH=backend y solo después de backup verificado y restauración aislada:
- Plan de solo lectura: PYTHONPATH=backend python -m app.migrate --dry-run
- Verificación de solo lectura: PYTHONPATH=backend python -m app.migrate --verify
- Aplicación: definir MIGRATE_CONFIRM=I_HAVE_A_BACKUP y ejecutar PYTHONPATH=backend python -m app.migrate apply.

No utilizar el flujo de inicialización de Compose contra producción. La adopción en producción requiere el runbook de backup, restauración aislada, verificación y aprobación correspondientes.
