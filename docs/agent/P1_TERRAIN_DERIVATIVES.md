# P1 L4 — Derivados topográficos MDT05

## Fuente y semántica

- Dataset: CNIG/IGN MDT05 primera cobertura, 5 m, época 2008–2015.
- Servicio: WCS INSPIRE del MDT, cobertura `Elevacion25830_5`.
- CRS horizontal: EPSG:25830.
- Altura: ortométrica; el catálogo consultado no identifica el modelo de geoide concreto.
- Reutilización: CC BY 4.0, con atribución IGN/CNIG.
- El MDT representa terreno desnudo, no superficie de nieve.

## Derivados

El adaptador calcula sobre el ráster real recibido:
- Pendiente en grados mediante Horn 3×3.
- Orientación de la dirección de máxima pendiente descendente, azimut horario desde norte de cuadrícula.
- Estadísticos y conteos de orientación en bandas altitudinales de 250 m.
- Conteo de celdas descartadas por borde o NoData.

Solo se puntúan píxeles cuyo vecindario 3×3 completo es válido. NoData no se rellena ni se interpola. Se exige malla norte-arriba, sin rotación, y resolución nativa 5 m. Si no hay vecindarios completos, el estado expresa insuficiencia.

## Límites

- La derivación se aplica al recorte solicitado, no produce por sí misma una tabla persistente por pista.
- No se asocia a geometrías OSM ni a trazados no certificados.
- No deriva espesor, SWE, estado del manto, transitabilidad o apertura.
- El datum vertical exacto debe verificarse en metadatos de producto antes de combinar cotas con observaciones de otras fuentes.
- La validación con planos sintéticos prueba la implementación matemática, no la exactitud del DEM ni la precisión de las pistas.

## Reproducibilidad

- Algoritmo: `HORN_3X3`, versión `1.0`.
- Tamaño de píxel de entrada: 5 m.
- Máscara de validez original conservada.
- El hash SHA-256 corresponde al GeoTIFF original descargado.
