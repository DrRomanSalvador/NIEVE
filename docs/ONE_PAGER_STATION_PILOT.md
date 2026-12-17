# NIEVE — MVP de plataforma predictiva de nieve

**Del dato fragmentado a la evolución del manto:** observaciones + previsión multimodelo + satélite + topografía + modelo físico-estadístico.

## Qué es
Una plataforma preoperacional para integrar datos meteorológicos/nivológicos y desarrollar análisis trazables. El predictor de evolución del manto aún no está calibrado ni validado; la granularidad por pista exige GIS oficial y validación espacial.

## Arquitectura objetivo: cinco capas
1. Observaciones: AEMET, SAIH Ebro, ERHIN/MITECO y campañas de campo.
2. Previsión: ECMWF IFS/AIFS/ENS y ensembles.
3. Satélite: Sentinel-1/2 y Copernicus CLMS.
4. Terreno: CNIG MDT05, pendiente, orientación y exposición.
5. Modelo: balance de masa/energía, asimilación, calibración y backtest.

## Evidencia pública localizada
- ECMWF: 3 inicializaciones/9 GRIB2 descargados; el segundo probe repitió los mismos ciclos de PR #93, no son dos ciclos adicionales.
- Sentinel-2: 3 escenas reales L2A COG procesadas en un tile.
- ERHIN: 44 registros de campo, 22 sitios, dos fechas; 38 MEASURED y 6 UNREAD (periodo: campañas 2013/14; métrica: registros por estado; intervalo: dataset completo; fuente: data/erhin_field_campaign_2013_2014.json).
- SAIH Ebro: fichas/resúmenes N003 Canal Roya (1971 m) y N004 Bachimaña (2220 m) con altura/SWE; serie bruta histórica no ingerida.
- CLMS: SWE diario 5 km, FSC 20 m y productos de estado de nieve 60 m.
- CNIG MDT05: derivados de elevación, pendiente y orientación integrados.
- Aramón: estados operativos individuales de pistas; espesores comunicados por sector.

## Entregables tras superar los gates de validación
- Integración de fuentes con licencia, procedencia, frescura y QC.
- Motor físico multicapa con balance conservativo de masa/energía.
- Asimilación de estaciones y satélite respetando soporte y errores.
- Calibración física y estadística sin leakage.
- Backtest temporal y espacial con benchmarks y métricas probabilísticas.
- Panel/API de previsión, escenarios, incertidumbre, explicación y abstención.

## Estado real hoy
NieveOps está desplegado por separado. La línea de predicción de nieve continúa en demo; el baseline es experimental, de una capa y no calibrado. Los calibradores estadísticos están probados con fixtures, no ajustados con observaciones independientes. Los ciclos ECMWF descargados no son adicionales respecto a PR #93. El join ERHIN no obtuvo GML: el probe no pudo verificar robots.txt. No hay dataset coincidente ni backtest OOS de forecast/manto. Panticosa no es evaluable como holdout predictivo. Consulte [la matriz de gates](agent/SCIENTIFIC_GATE_STATUS_2026-12-15.md).

## Propuesta
Contrato de implantación/evaluación por hitos, condicionado a adquisición autorizada de datos, implementación del motor físico, calibración, backtest y aceptación con evidencia. No se comercializa un predictor terminado ni validado. No se ofrece decisión automática de apertura/seguridad ni se afirma espesor medido por pista. El endpoint gratuito de Open-Meteo integrado en producción es solo para uso no comercial; cualquier actividad promocional, piloto o servicio empresarial requiere licencia comercial y endpoint de cliente, o una fuente alternativa con derechos comerciales verificados. Esa licencia no está configurada actualmente.

**Condiciones económicas:** presupuesto individual tras delimitar alcance; precio, calendario, SLA, responsabilidades, propiedad intelectual y revisión jurídica pendientes.