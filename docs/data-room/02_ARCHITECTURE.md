# Arquitectura — estado documentado

La arquitectura descrita en el README del baseline incluye backend Python/FastAPI, interfaz web, PostgreSQL/PostGIS, registro de fuentes, adaptadores, productos de forecast, datos satelitales/topográficos y componentes de modelización.

## Límites operativos

- Railway muestra NIEVE en SUCCESS; la consulta no devolvió SHA desplegado. No se atribuye el deployment al SHA 280ce776 sin comprobación adicional.
- El README baseline describe persistencia NWP incompleta con `NWP_SCHEMA_MISSING`.
- El motor sigue descrito como experimental/no calibrado.
- Los endpoints y capturas de la demo no se han vuelto a ejecutar ni capturar en esta fase.
- La estructura completa de tablas y los flujos de producción requieren inspección del código y pruebas de integración antes de entregar.

## CI observada en 280ce776

Tests backend, PostgreSQL y PostGIS integration: SUCCESS. Governance y browser E2E: FAILURE. Probes comerciales y live omitidos/skipped.
