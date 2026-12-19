# MVP Status — NIEVE Data Intelligence

## Ahora
- PR #179 (rama `feat/ops-data-trust`): motor `app/data_trust.py` + `GET /api/ops/data-trust` + 9 tests. Abierto, sin desplegar.
- PR de dashboard `feat/trust-dashboard`: `frontend/trust.html|js|css`, enlace "Fiabilidad" en la navegación, 6 tests estáticos. Depende de #179 para mostrar datos.

## Siguiente
1. Historial persistente de cambios de estado (Postgres, migración no destructiva).
2. Políticas configurables por fuente con autor y fecha.
3. Informes CSV/PDF con periodo y limitaciones.
4. Alertas deduplicadas y paginación de `/api/alerts`.

## Bloqueos
- GitHub solo lectura sobre el repo original: todo va por fork y PR.
- Panticosa [AUSENTE] en endpoints de producto.
- Sin credenciales ni datos privados de Aramón.
