# NivoFusion-Pyrenees (NIEVE)

**Versión de software:** 0.6.1  
**Estado:** prototipo experimental para exploración de escenarios y evaluación en modo sombra.

NivoFusion-Pyrenees combina previsión meteorológica, catálogo sectorial, indicadores físicos modelados y persistencia PostgreSQL/PostGIS. No es un sistema operativo de estación ni un predictor validado de apertura, tránsito, seguridad o peligro de aludes.

## Estado real de producción — 13 diciembre 2026

- Deployment Railway `56c0ab5f-bebf-42a8-bcc6-0c0864bc41c2`: SUCCESS, SHA `87edb4530036f3a9141ad62a7d68ebfaf39d74b7`, región sfo.
- GET `/api/health` a las 19:12:37 UTC: HTTP 200; `persistence.state=ready`; PostGIS 3.7.0; `persistence.auto_init=true`.
- La variable Railway `PERSISTENCE_AUTO_INIT` no estaba configurada. El código aplica el valor por defecto `true`.
- Los logs de Railway registraron inicialización automática durante peticiones HTTP en el despliegue anterior. No fue una migración versionada ejecutada mediante el workflow `production-migrate`.
- Algunas peticiones de predicción devolvieron HTTP 503 con error `ValueError`; otras posteriores devolvieron HTTP 200. La causa raíz de esos errores no está verificada.
- `ready` acredita que la sonda técnica encuentra las extensiones y tablas requeridas en el momento de la consulta. No acredita integridad científica, completitud de datos ni validación del modelo.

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

`PERSISTENCE_AUTO_INIT=true` conserva el comportamiento histórico: la inicialización de esquema y catálogo puede ejecutarse durante una petición y emite un log estructurado. `false` impide DDL/DML de inicialización y falla cerrado con HTTP 503 antes de simular cuando falta el esquema. Con esquema listo, la persistencia normal continúa.

El valor por defecto del código sigue siendo `true`. Cambiar la configuración de producción requiere decisión del propietario y debe hacerse después de migración y verificación.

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