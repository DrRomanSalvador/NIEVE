# ADR-S9G-001 — Glosario, tiempos, dificultad y marca

- Estado: ACCEPTED; nombre definitivo BLOCKED_OWNER.
- Fecha: 2026-12-14.
- Alcance: S9g / D8, D9, D12, D14, D15.

## Marca
`config/brand.yaml` es la fuente única del nombre visible. El nombre de trabajo es NIEVE hasta decisión del propietario. El frontend y el título de API lo leen desde `/api/brand`. No se fija nombre comercial definitivo.

## Tiempo
La vista de usuario presenta el primer instante del pronóstico en Europe/Madrid y una etiqueta relativa. El instante de emisión del modelo no se muestra como conocido porque no forma parte de los metadatos actuales. ISO/UTC, capture_id y snapshot_id quedan en Detalles técnicos colapsado.

## Dificultad
Se conserva el código canónico del catálogo y se traduce la etiqueta visible a español, inglés o francés según el idioma del navegador. Cada nivel incluye un símbolo geométrico y su forma textual, además del color existente.

## Glosario
Las definiciones ROS, P10–P90, continuidad física estimada y clases de procedencia se han derivado de `engine.py`, `main.py` y la documentación. La continuidad se describe como proporción de miembros que satisfacen simultáneamente los criterios físicos internos; no se presenta como probabilidad de apertura o seguridad. Las ambigüedades restantes se reservan a confirmación del propietario.
