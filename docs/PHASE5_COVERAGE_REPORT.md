# Fase 5 — cobertura y validación de fuentes

Snapshot de evidencia: 13-12-2026. Último descubrimiento completado: workflow #53, run 49157480481, SHA `0add8f1192bafa75f2c9731025178ac16ebda4f0`. Artefacto 16694387768, SHA-256 `29de69583ad6bc1427fe4ed55f36efb7d77c2d53a5503b32401c4b514867698d`.

## Estado de las fuentes

| Fuente | Estado | Evidencia descargada | Límite |
|---|---|---|---|
| OSM pistas nombradas downhill/nordic (BBOX provisional) | DESCARGADA | 133 geometrías; SHA-256 `24a1dfdf32d61194b3af746e007147c34e2f89e6453bf1e35e960cf7bc159d4b` | BBOX 42.64,-0.48,42.84,-0.20; no es límite oficial y no hay correspondencia validada con catálogo de pistas |
| OSM resolver 15 km | DESCARGADA | 6 polígonos, 688 objetos aerialway, 739 objetos piste:type y 590 features con nombre | Candidatos OSM; objetos seleccionados por Overpass around, los polígonos pueden extenderse fuera del círculo |
| Copernicus DEM GLO-30 | DESCARGADA | 1 GeoTIFF, 3600×3600, EPSG:4326, pixel 1 arc-second, 42,439,698 bytes; SHA-256 `8de22cc0acebb4d203bca3cdfe3735a201cae9f95bbc4b264f6da423c7dba130` | DSM, no DTM; metadatos GeoTIFF sin unidad ni datum vertical; no hay calibración independiente |
| IGN/CNIG MDT / PNOA LiDAR | NO_INTEGRADA | Ningún raster descargado | Cobertura y licencia por producto no verificadas |
| Sentinel-1 GRD / Sentinel-2 L2A | NO_INTEGRADA | Sin raster descargado | STAC discovery no equivale a producto descargado ni a máscara de calidad validada |
| Copernicus HR-S&I | NO_INTEGRADA | Sin producto descargado | Sin validación de cobertura/fecha |
| ERA5-Land, AEMET, SAIH Ebro, Météo-France | NO_INTEGRADA | Sin series integradas | Acceso, inventario de estaciones y condiciones de reutilización pendientes |
| Observaciones de nieve de estación/campo | AUSENTE / NO VERIFICADO | Ninguna serie aportada | No hay espesor, densidad, agua líquida, protocolo ni incertidumbre de referencia |

## Control OSM previo

El resolver consulta primero Baqueira Beret como dominio de control conocido, con radio 15 km. Resultado: 831 elementos, 1 polígono landuse=winter_sports, 580 objetos aerialway y 250 objetos piste:type. Snapshot OSM: 2026-12-13T20:06:51Z. El control pasó porque devolvió al menos un polígono válido.

## AOI objetivo

Centro de búsqueda: 42.77 N, -0.36 W. Radio: 15,000 m. Fuente: OpenStreetMap Overpass API; snapshot OSM: 2026-12-13T20:06:51Z. Resultado: 1,433 elementos, 1,433 geometrías, 6 polígonos landuse=winter_sports, 688 objetos aerialway, 739 objetos piste:type y 590 features con nombre.

| Nombre OSM | Objeto | Geometría | Vértices | Centroide geométrico (lat, lon) |
|---|---|---|---:|---|
| Estación de Esquí Aramón Formigal | way/27163365 | Polygon | 85 | 42.77224, -0.40335 |
| Estación de Esquí Aramón Panticosa | way/27163382 | Polygon | 64 | 42.70256, -0.27201 |
| Le Somport | way/758138466 | Polygon | 17 | 42.79436, -0.53948 |
| Artouste | way/1041621662 | Polygon | 85 | 42.90089, -0.38352 |
| Estación de esquí de Candanchú | relation/3478130 | Polygon | 94 | 42.77872, -0.54027 |
| Estación Invernal de Astún | relation/3479356 | Polygon | 79 | 42.80589, -0.49738 |

Los centroides son cálculos geométricos de los polígonos, no coordenadas oficiales de estación. La consulta no selecciona una estación. Se conservan Formigal y Panticosa como candidatas separadas; también aparecen otros dominios próximos.

## Copernicus DEM GLO-30

Fichero: data/dem/Copernicus_DSM_COG_10_N42_00_W001_00_DEM.tif. CRS EPSG:4326; bounds [-1.00013889, 42.00013889, -0.00013889, 43.00013889]; resolución angular 0.0002777778 grados; 3600×3600; float32; NoData no declarado y máscara GDAL all_valid. La referencia y el BBOX provisional quedan cubiertos.

El producto está identificado como digital surface model. Los tags GeoTIFF sólo declaran AREA_OR_POINT=Point; no declaran unidades ni datum vertical. Por tanto, no se etiqueta como DTM, no se infiere elevación del terreno desnudo y no se usa para espesor, densidad, porosidad, estado de pista o apertura.

## Salidas reproducibles

- Artefacto CI: 16694387768 (run 49157480481).
- GeoJSON OSM resolver: SHA-256 `ec83f1a9c2137efcc7c1f8395969dd333092618608b03c4c4f5c9ce79af3a3b6`.
- Resumen JSON: SHA-256 `13378a3ad2e0784ae58a67f951ef9fe4a0b7d8cf1c35dd3409918e5694d818ec`.
- DEM GeoTIFF: SHA-256 `8de22cc0acebb4d203bca3cdfe3735a201cae9f95bbc4b264f6da423c7dba130`.

## Dictamen de Fase 5

[VERIFICADO] Hay descubrimiento y descarga reproducible de candidatos OSM y un tile DSM Copernicus. [AUSENTE / NO VERIFICADO] No hay DEM de terreno validado, tracks GPS, Sentinel-1/2 descargados, observaciones de nieve de campo ni calibración independiente.

[MODELADO] Las geometrías OSM no demuestran límites oficiales, apertura, transitabilidad, estado de pista ni seguridad. El DSM no es un DTM. Ninguno de estos artefactos se ha fusionado con el motor de predicción. C9 permanece en PR #14, sin merge a main.
