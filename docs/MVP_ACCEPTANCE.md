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
- [ ] Aislamiento por organización y permisos por usuario (la clave compartida no lo sustituye).
- [ ] Integración de la API de planificación en el frontend y gestión segura de credenciales.
Estado global: PROTOTIPO con MVP FUNCIONAL parcial; no TÉCNICAMENTE COMERCIALIZABLE. Los tests de esta rama no se han ejecutado; no marcar criterios como aceptados hasta ejecutarlos y revisar el resultado.
