# MVP Acceptance

- [x] Endpoint data-trust con tests unitarios y de contrato (PR #179).
- [x] Dashboard con KPIs, filtros, ficha, estados de carga/error (PR dashboard).
- [ ] Historial persistente verificable.
- [ ] Políticas configurables con auditoría.
- [ ] Informes CSV/PDF.
- [ ] Alertas sin duplicados.
- [ ] Acceso externo sin asistencia técnica (requiere despliegue).
- [x] Demand observations require an explicit `open` state; missing operating status is not inferred. Regression test added; execution pending.
- [ ] API de planificación protegida por clave compartida de 32+ caracteres y fail-closed (`NIEVE_OPERATIONS_API_KEY`); implementación y tests añadidos en esta rama, pendientes de ejecución local.
- [x] Endpoint autenticado de contexto turístico IAEST (marzo 2026) separado de las observaciones y del cálculo de plantilla de cada estación; test añadido, ejecución pendiente.
- [ ] Aislamiento por organización y permisos por usuario (la clave compartida no lo sustituye).
- [ ] Integración de la API de planificación en el frontend y gestión segura de credenciales.
Estado global: PROTOTIPO con MVP FUNCIONAL parcial; no TÉCNICAMENTE COMERCIALIZABLE. Los tests de esta rama no se han ejecutado; no marcar criterios como aceptados hasta ejecutarlos y revisar el resultado.

- [x] Nevasport forecast exposed through authenticated `/api/v1/operations/forecast-context`, with attribution, explicit validity and forecast-only semantics; Formigal Weather remains UNVERIFIED (regression test added; execution pending).

- [ ] Expired local Formigal snapshot removed. Authenticated endpoint fetches the published JSON on demand, validates timestamps, coordinates, columns and physical ranges, and fails closed after six hours. Live source retrieval and regression tests remain unverified; Actions runner has not executed them.
