# MVP Architecture

- Backend FastAPI existente; sin reescritura.
- `app/data_trust.py`: evaluación pura (sin I/O) + `build_data_trust()` que consume `realtime_situation`.
- `GET /api/ops/data-trust`: solo lectura, `Cache-Control: no-store`.
- Frontend: página estática servida por el mount `/static`, JS sin dependencias, mismo origen.
- Persistencia futura: Postgres existente; sin migraciones destructivas.
- Aislamiento multiempresa y autenticación: [AUSENTE] en el MVP.
