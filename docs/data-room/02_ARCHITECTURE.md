# Arquitectura — estado documentado

La arquitectura descrita en el README del baseline incluye backend Python/FastAPI, interfaz web, PostgreSQL/PostGIS, registro de fuentes, adaptadores, productos de forecast, datos satelitales/topográficos y componentes de modelización.

## Producción

Railway confirma que el deployment `d54d865f-7531-4761-8f43-7d13dbf2e50f` está SUCCESS y ejecuta exactamente el commit `280ce77601d9e4aaab37ad70ed7f040da4445abc` desde `main`. La rama de valoración parte de ese SHA y no se ha desplegado.

## CI del SHA desplegado

- Backend tests, PostgreSQL integration, PostGIS schema integration, W42 audit y free-execution policy: SUCCESS.
- Governance: FAILURE por 3 enlaces broken y 7 resultados externos no verificados/transitorios.
- Browser E2E: FAILURE, 116 passed, 18 failed, 46 skipped. Los fallos se repiten en dos asserts sobre la opción Open-Meteo en 9 perfiles; DOM la muestra disabled pero Playwright `toBeDisabled` devuelve enabled.
- Upload de artifacts: FAILURE por cuota de almacenamiento agotada.
- Probes commercial-package, ECMWF y Aramón: SKIPPED.

## Límites operativos

El README baseline describe persistencia NWP incompleta con `NWP_SCHEMA_MISSING` y motor experimental/no calibrado. Deployment SUCCESS no acredita cada conector, fuente, forecast o exportación. No hay evidencia de latencia live medida ni capturas re-verificadas en esta fase.
