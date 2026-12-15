# NIEVE — MVP de plataforma predictiva de nieve

**Del dato fragmentado a la evolución del manto:** observaciones + previsión multimodelo + satélite + topografía + modelo físico-estadístico.

## Qué es
Una plataforma predictiva en desarrollo para estimar la evolución del manto y proporcionar escenarios con incertidumbre, procedencia y control de calidad. Diseñada para Formigal y Panticosa; granularidad por pista condicionada a GIS oficial y validación espacial.

## Cinco capas
1. Observaciones: AEMET, SAIH Ebro, ERHIN/MITECO y campañas de campo.
2. Previsión: ECMWF IFS/AIFS/ENS y ensembles.
3. Satélite: Sentinel-1/2 y Copernicus CLMS.
4. Terreno: CNIG MDT05, pendiente, orientación y exposición.
5. Modelo: balance de masa/energía, asimilación, calibración y backtest.

## Evidencia pública localizada
- ECMWF: 3 ciclos distintos y 9 GRIB2 descargados en el probe técnico.
- Sentinel-2: 3 escenas reales L2A COG procesadas en un tile.
- ERHIN: 44 registros de campo, 22 sitios, dos fechas; 38 MEASURED y 6 UNREAD (periodo: campañas 2013/14; métrica: registros por estado; intervalo: dataset completo; fuente: data/erhin_field_campaign_2013_2014.json).
- SAIH Ebro: N003 Canal Roya (1971 m) y N004 Bachimaña (2220 m), con altura de nieve y SWE.
- CLMS: SWE diario 5 km, FSC 20 m y productos de estado de nieve 60 m.
- CNIG MDT05: derivados de elevación, pendiente y orientación integrados.
- Aramón: estados operativos individuales de pistas; espesores comunicados por sector.

## Qué recibe Aramón
- Integración de fuentes con licencia, procedencia, frescura y QC.
- Motor físico multicapa con balance conservativo de masa/energía.
- Asimilación de estaciones y satélite respetando soporte y errores.
- Calibración física y estadística sin leakage.
- Backtest temporal y espacial con benchmarks y métricas probabilísticas.
- Panel/API de previsión, escenarios, incertidumbre, explicación y abstención.

## Estado real hoy
El baseline actual es experimental, de una sola capa y no calibrado. Los calibradores estadísticos están integrados con fixtures, no ajustados con observaciones reales. Railway permanece en demo, sin scheduler ni forecast comercial activo. El join ERHIN no obtuvo GML por robots.txt. El predictor completo y su backtest aún deben implementarse.

## Propuesta
Contrato de implantación del MVP predictivo con hitos y aceptación por evidencias: datos/licencias; motor físico; calibración; backtest; despliegue y transferencia. No se ofrece decisión automática de apertura/seguridad ni se afirma espesor medido por pista.

**Condiciones económicas:** presupuesto individual tras delimitar alcance; precio, calendario, SLA, responsabilidades, propiedad intelectual y revisión jurídica pendientes.