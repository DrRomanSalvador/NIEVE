# Data Dictionary (parcial)

## /api/ops/data-trust
- `availability`: agregado de veredictos. Fórmula: FRESCO>0 y sin brechas → COMPLETA; FRESCO>0 con brechas → PARCIAL; FRESCO=0 → SIN_DATOS_UTILIZABLES; sin fuentes → SIN_FUENTES.
- `sources.<key>.verdict`: FRESCO | VENCIDO | SIN_DATOS | DESACTIVADO | SIN_POLITICA | SIN_EDAD.
- `sources.<key>.age_seconds`: antigüedad del último dato informada por la fuente; `null` si no se informa.
- `sources.<key>.max_age_seconds`: umbral de política declarada; `null` si no existe.
- `counts`: recuento por veredicto sobre las fuentes evaluadas.
- `breaches`: fuentes VENCIDO o SIN_DATOS.

Campos no documentados en la fuente (proveedor, categoría, licencia, último error) se muestran como AUSENTE.
