# Adquisición histórica ERHIN/MITECO (2026-12-17)

Estado: documentos adquiridos y catalogados con SHA-256; series numéricas **no** extraídas salvo el dataset de campo 2013-2014 ya existente. Issue #99 sigue abierto.

## Qué se ejecutó
`scripts/acquire_erhin_historical.py` recorrió las cuatro páginas oficiales y sus subpáginas ERHIN (17 páginas), con robots.txt fail-closed y Crawl-delay de 10 s, y descargó los documentos enlazados. Manifest: `data/erhin_historical_acquisition_manifest.json` (URL, fecha UTC, tamaño, SHA-256, categoría, licencia, parser, esquema, resumen estructural). Los originales quedan en `data/raw/` (ignorado por git); se reproducen con el mismo script.

## Resultado por categoría (derivado del manifest)
| Categoría | Adquiridos | Bloqueados | Fallidos |
|---|---|---|---|
| CARTOGRAPHIC_INVENTORY | 6 | 12 | 0 |
| CATALOG_PAGE | 17 | 0 | 0 |
| DERIVED_REPORT | 170 | 0 | 0 |
| GLACIER_MONITORING | 6 | 0 | 0 |
| MODELLED_ASTER_VAFN | 15 | 0 | 0 |
| PROGRAM_DOCUMENTATION | 3 | 0 | 0 |
| SATELLITE_REMOTE_SENSING | 12 | 0 | 0 |
| UNCLASSIFIED_DOCUMENT | 2 | 0 | 0 |

## Informes semanales por año hidrológico (nombres de fichero dentro de los ZIP descargados)
| Año hidrológico | Fechas distintas | Rango | PDF | Cuencas |
|---|---|---|---|---|
| 2019-2020 | 47 | 2019-11-19 a 2020-06-02 | 223 | Cantábrico, Duero, Ebro, España (total), Guadalquivir, Miño-Sil, Tajo |
| 2020-2021 | 22 | 2020-12-15 a 2021-05-09 | 123 | Cantábrico, Duero, Ebro, Guadalquivir, Miño-Sil, Tajo |
| 2021-2022 | 26 | 2021-12-14 a 2022-05-31 | 167 | Cantábrico, Duero, Ebro, España (total), Guadalquivir, Miño-Sil, Tajo |
| 2022-2023 | 25 | 2022-12-11 a 2023-05-30 | 169 | Cantábrico, Duero, Ebro, España (total), Guadalquivir, Miño-Sil, Tajo |
| 2023-2024 | 21 | 2024-01-16 a 2024-06-04 | 130 | Cantábrico, Duero, Ebro, España (total), Guadalquivir, Miño-Sil, Tajo |
| 2024-2025 | 22 | 2025-01-14 a 2025-06-10 | 151 | Cantábrico, Duero, Ebro, España (total), Guadalquivir, Miño-Sil, Tajo |
| 2025-2026 | 18 | 2026-01-06 a 2026-05-12 | 121 | Cantábrico, Duero, Ebro, España (total), Miño-Sil, Tajo |

Total: 1091 PDF en 170 ZIP; 7 sin fecha literal. No hay informes semanales descargables anteriores a 2019-11-19 en las páginas revisadas. Los PDF semanales son salidas del modelo ASTER (informe derivado), no observación.

## Bloqueos exactos
- `gis.miteco.gob.es`: robots.txt no obtenible (conexión reiniciada / servidor desconectó). Fail-closed: 8 descargas SHP/GML y 4 PDF de metadatos sin solicitar. Se necesita que el propietario obtenga los ficheros por canal oficial o que MITECO restablezca robots.txt.
- Los 4 `lyr-*.zip` de `www.miteco.gob.es` son ficheros de capa ArcGIS de ~2 KB, no geodatos.
- Series VAFN 1987-2021 por cordillera: PDF de una página sin texto (gráfico); no se digitalizó ningún valor.
- Campañas de pértigas y telenivómetros por estación: MITECO no publica tablas descargables en las páginas revisadas; solo existe el dataset 2013-2014 (44 registros, 22 sitios), sin coordenadas.
- Compendio 1984-2008 (Libro ERHIN) descargado; sus tablas no se han extraído en esta revisión (existe el adaptador `miteco_erhin_book.py`).

## Persistencia
Migración `database/migrations/20261217_002_erhin_historical_provenance.sql` (aditiva) y rollback `database/rollbacks/...down.sql`. Probadas en PostGIS 16 efímero: upgrade, reaplicación, restricciones, rollback y re-upgrade. **No aplicada en producción**; no está en `REQUIRED_COLUMNS`, de modo que `/ready` no cambia. Carga idempotente: `scripts/ingest_erhin_historical.py` (solo BD local salvo autorización explícita).

## API
`GET /api/v1/observations/erhin/historical-coverage` (solo lectura, paginado, filtros `category` y `status`) expone cobertura, procedencia, bloqueos y lagunas conocidas.
