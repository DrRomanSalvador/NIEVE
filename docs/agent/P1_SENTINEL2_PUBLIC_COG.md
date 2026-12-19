# P1 L3 — Sentinel-2 L2A público en COG

## Implementación

- Catálogo STAC Earth Search, colección `sentinel-2-c1-l2a`.
- COG públicos en AWS Open Data; no requiere cuenta ni token.
- Descarga por ventanas COG de Green B03, SWIR1 B11 y SCL, en ventana geográfica limitada.
- Alineación de Green a la malla de 20 m de SWIR/SCL mediante WarpedVRT.
- NDSI calculado con escalas y offsets del producto; umbral de cribado por defecto 0,4.
- Máscara SCL conservadora: solo clases de terreno 4, 5 y 11; excluye nube, sombra, agua, no-data y no clasificado.
- Devuelve por separado fracción NDSI de cribado y fracción SCL clase 11; no las confunde con espesor o SWE.
- SHA-256 de la ventana de píxeles procesada, URLs de activos, escena, fecha, cobertura nubosa, CRS y resolución.

## Licencia y activación

El Registro de Datos Abiertos de AWS describe el acceso Sentinel-2 como gratuito, completo y abierto y enlaza el aviso legal Sentinel. El aviso legal europeo permite reproducir, distribuir, comunicar, adaptar y combinar datos Sentinel. Sin embargo, la colección STAC de Earth Search declara `license: proprietary` mientras enlaza ese aviso legal. Esta discrepancia se conserva como bloqueo de revisión; el adaptador no cambia el estado de la fuente a ACTIVA hasta capturar y reconciliar los términos aplicables al alojamiento y redistribución.

Atribución para productos modificados: `Contains modified Copernicus Sentinel data [year]`.

## Límites científicos

- NDSI >= 0,4 es una clasificación de cribado configurable, no el producto CLMS FSC validado.
- SCL clase 11 es la clasificación del producto Sentinel-2, no medición de campo.
- Cobertura válida depende de nubosidad, sombra, agua, vegetación, geometría y fecha de adquisición.
- Una escena solo se acepta si su bbox cubre íntegramente el bbox solicitado y contiene B03, B11 y SCL.
- No se infieren espesor, densidad, SWE, estabilidad, continuidad física de pista, transitabilidad o apertura.
- El SHA-256 es de la ventana de píxeles derivada; no se presenta como hash de los ficheros COG completos.

## Verificación

Las pruebas sintéticas verifican escalado, alineación, NDSI, SCL, host allowlist y endpoint. Un job separado consulta STAC y procesa una ventana COG real en Formigal. Un sondeo real no constituye validación independiente ni calibración.

## Sondeo real de tres escenas — 15/12/2026

[VERIFICADO] El workflow de solo lectura completó tres ventanas temporales no solapadas, con tres IDs de escena distintos, descargó y procesó B03/B11/SCL desde COG:
| Adquisición UTC | Escena | Nubosidad escena | Píxeles terrestres válidos | Fracción NDSI | SCL clase 11 |
|---|---|---:|---:|---:|---:|
| 30/03/2026 10:59 | S2C_T30TYN_20260330T105645_L2A | 71,597 % | 62.732 | 83,769 % | 95,109 % |
| 27/04/2026 11:09 | S2B_T30TYN_20260427T110056_L2A | 64,484 % | 35.930 | 3,446 % | 4,470 % |
| 29/05/2026 10:59 | S2C_T30TYN_20260529T105105_L2A | 2,428 % | 114.465 | 0,462 % | 0,963 % |

Hashes SHA-256 de las ventanas procesadas:
- 30/03: `c6e82f31787b76ebe6143fbcd4e87642af5424f956793caa80c5292381467e87`
- 27/04: `93cc280b423449269bef40e09b3d44e155575ae17c9573d74afa1c6f14445c06`
- 29/05: `7e1bdb17200d3725721bc1fc890a6b3cdf28a6766fd0cb45dcc22f7d995d47b0`

Las tres escenas pertenecen al tile 30TYN; acreditan adquisición temporal y decodificación real, no validación espacial independiente. Las dos primeras escenas presentan nubosidad alta y el resultado debe interpretarse junto a la máscara de píxeles válidos. La discrepancia NDSI/SCL se conserva, no se promedia ni se oculta. La fuente sigue DISCOVERED hasta resolver la metadata de licencia y realizar validación independiente de cobertura.


## Control de integridad espacial — 17/12/2026

La adquisición no acepta una ventana raster recortada como si cubriera el AOI solicitado. Antes de leer píxeles se comprueba que la malla B11 sea proyectada en metros, norte-arriba, sin rotación y a 20 m; además, los límites proyectados completos del AOI deben quedar dentro de la cobertura raster. Se rechazan peticiones parciales en vez de calcular fracciones sobre una subventana silenciosamente reducida. El umbral NDSI admite el dominio físico matemático [-1, 1], con valor de cribado por defecto 0,4.

La prueba de regresión extiende el AOI más allá del COG y exige rechazo explícito. Esto fortalece la integridad geométrica del procesamiento; no añade escenas, mosaicos, persistencia, calibración ni validación de campo.


El sondeo reproducible también registra el tile MGRS. Cuando el proveedor omite `s2:mgrs_tile` en las propiedades STAC, se recupera exclusivamente del identificador canónico del producto Sentinel; si tampoco está presente, queda nulo. La respuesta conserva el bbox del Item y declara que la selección actual escoge la adquisición más reciente entre los candidatos que cumplen cobertura completa del AOI y límite de nubosidad de escena. La nubosidad del Item es metadato de escena, no una estimación de nubosidad específica del AOI.
