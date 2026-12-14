# ADR-S9D-001 — admisión de anclajes públicos del estado inicial

- Estado: ACCEPTED_POLICY / ADAPTERS_BLOCKED_OWNER
- Fecha de revisión de términos: 2026-12-14
- Alcance: S9d, D2 y D4
- Motor protegido: `backend/app/engine.py` no se modifica.

## Problema

El motor solo recibe una observación nivológica sectorial fresca de Aramón o utiliza `synthetic_unobserved_prior`. La observación de Aramón es un rango de espesor sectorial; el SWE se deriva mediante un prior de densidad y no es una medición de SWE ni de la pista individual.

## Regla de admisión

1. Toda fuente empieza como `NOT_CONFIGURED`; ausencia de credenciales, feed o acceso se representa como `BLOCKED_OWNER`, sin datos de sustitución.
2. Una licencia revisada en documentación no equivale a una comprobación de licencia/condiciones en tiempo de ejecución.
3. Los datos se almacenan y presentan como fuente separada, con hora, coordenadas, cota, distancia horizontal y desnivel respecto a cada pista cuando esos metadatos existan.
4. ERA5-Land y SAFRAN/S2M son productos de reanálisis/modelo, no mediciones de estación. Sentinel-2/MODIS aportan cobertura/clasificación de nieve, no espesor ni SWE.
5. Ninguna fuente modifica el estado inicial hasta superar W6 con partición temporal estrictamente hacia delante y comparación contra el baseline sintético.
6. La admisión exige mejora fuera de muestra en el error predefinido y publicación de sesgo, RMSE, cobertura y anchura de intervalos. Si faltan datos, la mejora no es reproducible o empeora cualquier criterio de seguridad acordado, se conserva `kind=synthetic`.
7. La decisión final de umbrales de aceptación y de qué error priorizar es BLOCKED_OWNER; no se ha inventado un umbral.

## Licencias y condiciones consultadas

| Fuente | Estado de términos | Reutilización comercial / obligación | Estado de datos |
|---|---|---|---|
| AEMET OpenData | TERMS_VERIFIED | Reutilización comercial permitida por condiciones de AEMET; no desnaturalizar y citar AEMET. | NOT_CONFIGURED; API key no aportada en este trabajo. |
| SAIH Ebro | REUSE_TERMS_NOT_VERIFIED | La web publica pluviómetros y estaciones; no se ha verificado licencia de reutilización comercial ni endpoint API estable. | BLOCKED_OWNER. |
| Météo-France Open Data | ETALAB 2.0 TERMS_VERIFIED | Uso comercial permitido; atribuir Météo-France y fecha de actualización. | NOT_CONFIGURED; sin credenciales ni serie emparejada. |
| ERA5-Land | COPERNICUS_PRODUCT_TERMS_VERIFIED | Uso bajo licencia Copernicus aplicable al producto; registro CDS y atribución visible/cita de dataset. Reanálisis, no observación. | NOT_CONFIGURED; descarga/backtest no ejecutados. |
| SAFRAN/S2M | DATASET_SPECIFIC_TERMS_NOT_VERIFIED | No se declara autorización comercial hasta revisar términos del producto concreto. | BLOCKED_OWNER; cobertura de Formigal/Panticosa no verificada. |
| Sentinel-2 | SENTINEL_DATA_LICENCE_VERIFIED | Acceso libre y abierto para usos lícitos, con atribución «Contains modified Copernicus Sentinel data [year]» si se modifica. | NOT_CONFIGURED; sin escena descargada ni clasificación procesada. |

Fuentes oficiales:
- AEMET reuse terms: https://www.aemet.es/es/nota_legal
- AEMET OpenData: https://www.aemet.es/es/datos_abiertos/AEMET_OpenData
- SAIH Ebro: https://saihebro.es/datos/
- Météo-France Etalab 2.0: https://confluence-meteofrance.atlassian.net/wiki/spaces/OpenDataMeteoFrance/pages/457803314/Quels+sont+les+droits+de+r-utilisation+et+comment+sourcer+les+donn-es+publiques+de+M-t-o-France
- Copernicus Products licence: https://ewds.climate.copernicus.eu/licences/licence-to-use-copernicus-products
- CDS terms: https://cds.climate.copernicus.eu/licences/terms-of-use-cds
- ERA5-Land documentation: https://confluence.ecmwf.int/spaces/CKB/pages/140385202/ERA5-Land+data+documentation
- Sentinel data licence: https://cds.climate.copernicus.eu/licences/ec-sentinel

## Implementación de API/UI en esta rama

- La API añade `initial_state.kind` (`anchored` si la condición existente `snow_observation` es verdadera; en otro caso `synthetic`), `anchor_source` y `anchor_date`.
- En estado sintético, la UI oculta SWE, espesor y agua drenada absolutos. Presenta Δ P50 de espesor respecto al espesor inicial y agua drenada acumulada respecto a cero solo cuando el dato está disponible; si falta el p50 inicial, muestra «No disponible».
- En estado anclado, se muestran las magnitudes existentes y se identifica fuente/fecha; el texto advierte que el rango es sectorial y que el SWE deriva de un prior de densidad.
- P10–P90 se denomina dispersión de simulaciones; no se llama intervalo calibrado.
- No se ha implementado ningún adaptador nuevo, no se ha ejecutado W6 y no se admite ninguna fuente pública nueva.

## Bloqueos / decisiones del propietario

- Acceso/credenciales y endpoints oficiales para AEMET, Météo-France, CDS y SAIH.
- Confirmación de cobertura/condiciones comerciales específicas de SAFRAN/S2M.
- Definición previa del objetivo de backtest, métricas primarias y umbral de mejora de W6.
- Confirmación de si se autoriza incorporar cada fuente al pipeline tras su validación.
