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
