# P1 L2 — gate de estabilidad ECMWF en tres ciclos

## Motivo

Las tres descargas previas de CI #1529, #1534 y #1539 seleccionaron el mismo ciclo 2026-12-15 06:00 UTC. Constituyen una sola observación temporal del proveedor, no tres ciclos distintos.

## Cambio técnico

`fetch_ecmwf_open_data(..., cycle_lag_hours=N)`:
- N debe ser entero no negativo, múltiplo de seis y dentro de `MAX_RUN_AGE_HOURS`.
- N=0 conserva el último ciclo común entre IFS, AIFS Single e IFS ENS.
- N=6 y N=12 solicitan los ciclos comunes anteriores.
- Se recuperan exactamente los tres productos para el mismo ciclo; si falta un producto, falla el bundle completo.
- No se mezclan ciclos ni se hace fallback a otro producto/ciclo.
- La selección se mantiene separada de la descarga/persistencia y no escribe en producción.

## Sondeo de estabilidad

El workflow read-only ejecuta lags 0, 6 y 12 horas, exige tres `run_issued_at_utc` distintos separados exactamente por seis horas y valida:
- IFS determinista completo.
- AIFS Single completo.
- IFS ensemble con los 50 miembros y los parámetros requeridos.
- Valores finitos y coherencia de ciclo en cada bundle.
- Nueve GRIB2 archivados, tamaño y SHA-256 recalculado frente al manifiesto.

## Interpretación

Tres ciclos completos prueban estabilidad técnica de adquisición y decodificación durante tres ciclos consecutivos. No demuestran independencia estadística entre IFS/AIFS, habilidad predictiva, calibración, calidad del manto ni mejora frente a un benchmark. La fuente sigue DISCOVERED hasta revisión de valores y gates científicos/comerciales.
