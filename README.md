# NivoFusion-Pyrenees (NIEVE)

Plataforma de evaluación y apoyo a decisiones de montaña en **modo sombra**. La release desplegada no dispone de evidencia científica suficiente para decidir aperturas, cierres, transitabilidad, seguridad, rescate ni peligro de aludes.

## Estado del release

La línea funcional de esta release incluye el piloto P0 en sombra, el adaptador ECMWF desactivado y los derivados topográficos CNIG MDT05 integrados en PR #82. La documentación de alcance, licencias y dependencias se alineó en PR #86.

Los identificadores de commits, deployments, workflows, smoke tests y estados de Railway son datos temporales: se mantienen en el checkpoint fechado y en el registro de ejecución de [issue #25](https://github.com/DrRomanSalvador/NIEVE/issues/25), no como afirmaciones dinámicas dentro de este README. La URL pública observada es https://nieve-production.up.railway.app. El estado de una release debe comprobarse contra el SHA concreto antes de usarla.
El detalle auditable y las dependencias externas están en [el checkpoint de release](docs/agent/RELEASE-CHECKPOINT-2026-12-15.md), [issue #25](https://github.com/DrRomanSalvador/NIEVE/issues/25) y [issue #78](https://github.com/DrRomanSalvador/NIEVE/issues/78).

## Qué incluye esta release

- Aplicación FastAPI y visor web, catálogo sectorial y horizontes de consulta meteorológica.
- Herramientas ejecutivas P0: escenarios editables, registro de decisiones local, exportación JSON/CSV y consulta determinista de evidencia con abstención.
- Registro de procedencia, estado y antigüedad de fuentes.
- Paquete comercial reproducible mediante CI: presentación, one-pager y guía de usuario.
- Piloto de datos públicos con inventario de fuentes y controles de licencia/procedencia.
- Adaptador de previsión ECMWF Open Data integrado en código, **desactivado por defecto** y sin superar todavía la puerta de activación por ciclos distintos.
- Adaptador CNIG MDT05: derivados de pendiente, orientación y bandas de elevación sobre ráster real, con máscara NoData y procedencia. Son variables de terreno desnudo; no son mediciones de nieve ni están enlazadas a geometrías oficiales de pista.

## Alcance actual y límites

- Alcance funcional comercial actual: piloto de evaluación en sombra para Formigal. Panticosa/Anayet y el gemelo GIS oficial no están acreditados como integrados.
- El mapa comunitario OpenSnowMap no es cartografía oficial de Aramón ni está conectado a las alertas o al modelo.
- Las derivadas MDT05 no certifican cotas de pista, geometría, longitud, estado del manto ni espesor.
- ECMWF está integrado como adaptador, pero permanece inactivo hasta completar sus puertas técnicas y de valor; los sondeos repetidos del mismo ciclo no cuentan como ciclos independientes.
- Open-Meteo comercial requiere plan/clave comercial y endpoint `customer-api.open-meteo.com`. El valor efectivo de `DATA_MODE`, `OPEN_METEO_API_KEY` y `OPEN_METEO_BASE_URL` en Railway no está verificado en esta revisión; por tanto, no se afirma que la previsión meteorológica comercial esté activa.
- El modo demo del código utiliza datos sintéticos. Los valores efectivos de configuración del proceso Railway no se deducen de los defaults del repositorio.
- El libro de decisiones y escenarios P0 reside en el navegador; no hay sincronización multiusuario, identidad autenticada ni auditoría inmutable del servidor.
- No hay backtest científico independiente, calibración por pista, observaciones de campo suficientes ni métricas OOS que acrediten rendimiento predictivo del manto.
- No existe feed oficial conectado de apertura/cierre ni autorización para decisiones operativas automáticas.
- Capturas Playwright y fixtures CI son pruebas de interfaz; no son observaciones de estación.

## Capas predictivas y estado de validación

La arquitectura se gobierna en [issue #78](https://github.com/DrRomanSalvador/NIEVE/issues/78):

1. Observaciones meteorológicas/nivológicas: requiere mediciones fechadas, georreferenciadas, control de calidad y calibración.
2. Previsiones multimodelo/ensembles: conservar ciclo, miembro, horizonte, procedencia y dependencia entre modelos.
3. Satélite: distinguir cobertura/clasificación de espesor o SWE.
4. Topografía oficial: derivados MDT05 implementados; asociación a pistas y verificación operacional pendientes.
5. Modelo físico-estadístico del manto: baseline, calibración y validación temporal/espacial independiente pendientes.

No se publicarán métricas de precisión, intervalos calibrados ni estados de pista hasta que exista referencia independiente y protocolo de validación reproducible.

## Licencias y datos

- Open-Meteo: la API gratuita no habilita uso comercial; el código requiere endpoint de cliente y clave de plan comercial. Consultar [precios](https://open-meteo.com/en/pricing) y [términos](https://open-meteo.com/en/terms).
- ECMWF Open Data: sujeto a CC BY 4.0 y a su atribución/disclaimer obligatorios. Integración en código no equivale a activación comercial.
- MDT05/CNIG: conservar atribución, época, resolución, CRS, datum vertical, NoData y checksum del producto.
- OSM/OpenSnowMap: datos y representación comunitarios sujetos a sus licencias y atribución; no son GIS oficial.
- No activar ni redistribuir un producto/API sin comprobar los términos del producto concreto, sus límites, atribución y derechos comerciales.

## Demo local desde clon limpio

Requisitos: Docker Engine, Docker Compose v2 y Python 3.

```bash
git clone https://github.com/DrRomanSalvador/NIEVE.git
cd NIEVE
./scripts/demo.sh
```

La demo utiliza datos sintéticos y una base PostGIS local. No representa observaciones reales.

Para detener la demo y eliminar su volumen local:

```bash
docker compose -p nieve-demo down -v
```

## Persistencia y migraciones

`PERSISTENCE_AUTO_INIT=false` es el default del código. `GET /ready` debe ser una sonda de solo lectura y no ejecutar DDL/DML. La configuración efectiva en Railway y la adopción de migraciones productivas deben comprobarse por separado.

Para una base existente, desde la raíz del repositorio y solo tras backup verificado y restore aislado:

```bash
PYTHONPATH=backend python -m app.migrate --dry-run
PYTHONPATH=backend python -m app.migrate --verify
MIGRATE_CONFIRM=I_HAVE_A_BACKUP PYTHONPATH=backend python -m app.migrate apply
```

No ejecutar el flujo de inicialización de Compose contra producción. La migración productiva exige el procedimiento de backup, restauración aislada, revisión y aprobación documentado en el repositorio.

## Pruebas y gobernanza

CI cubre pruebas Python, PostgreSQL/PostGIS, Playwright, auditoría de gobernanza, procedencia/claims, dependencias, SBOM y paquete comercial. Consultar el workflow asociado al SHA concreto antes de afirmar que una release está aprobada.

## Uso previsto

Evaluación técnica y apoyo a decisiones en modo sombra. Esta release no acredita aptitud para decisiones operativas; estas siguen bajo responsabilidad humana.
