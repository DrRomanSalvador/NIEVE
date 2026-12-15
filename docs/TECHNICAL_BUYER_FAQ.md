# FAQ técnico para comprador — NIEVE

## 1. ¿Qué es NIEVE?
Una plataforma/prototipo preoperacional para integrar y auditar fuentes meteorológicas y nivológicas y desarrollar un predictor de evolución del manto. El predictor multicapa calibrado y validado todavía no está disponible.

## 2. ¿Está ofreciendo ya una previsión operativa en producción?
No. La release actual de Railway está en DATA_MODE=demo, con scheduler desactivado y previsión comercial no configurada. El producto está preparado para demostración y para una implantación por hitos; no hay forecast de nieve activo en producción.

## 3. ¿Qué fuentes reales se han verificado?
ECMWF: tres ciclos distintos descargados (nueve GRIB2; periodo: 14–15/12/2026; métrica: inicializaciones/archivos; intervalo: 18Z, 00Z, 06Z; fuente: probes PR #93/#114). PR #114 repitió los mismos ciclos de PR #93: no satisface el requisito de dos ciclos adicionales. Sentinel-2: tres escenas L2A COG reales procesadas en un tile. CNIG MDT05: derivados topográficos integrados. ERHIN: 44 registros de campo en el repositorio (periodo: campañas 2013/14; métrica: observaciones; intervalo: dataset completo; fuente: data/erhin_field_campaign_2013_2014.json). SAIH Ebro: fichas/resúmenes de N003 Canal Roya y N004 Bachimaña con altura de nieve y SWE; no se ha ingerido aquí una serie temporal bruta histórica. CLMS SWE/FSC y MITECO ASTER/VAFN están identificados para ingesta.

## 4. ¿Hay mediciones de nieve por pista?
No hay profundidad/SWE medida individualmente en cada pista. SAIH y ERHIN aportan puntos/campañas de campo; Aramón publica estados operativos individuales y espesores agregados por sector. No se confunden estas variables.

## 5. ¿El motor está calibrado?
No. El motor actual es un baseline experimental de una sola capa y no calibrado. PR #95 integra métricas y calibradores estadísticos probados con fixtures, pero no están ajustados con observaciones reales independientes. Issue #109 cubre el motor multicapa.

## 6. ¿Qué se calibrará?
Parámetros físicos de fase de precipitación, densidad de nieve nueva, compactación, albedo/metamorfismo, balance energético, retención/percolación, sublimación y transporte eólico cuando haya datos identificables. Después se ajustará una corrección residual jerárquica y probabilística.

## 7. ¿Cómo se evita el leakage?
Separación por temporadas completas y bloques espaciales/estaciones; nested CV para selección; escenas, tormentas y ciclos correlacionados permanecen en el mismo fold; el test final se congela antes de ajustar.

## 8. ¿Qué métricas se publicarán?
Bias, MAE, RMSE, CRPS, Brier/BSS, reliability/ECE, cobertura/ancho de intervalos, IoU/F1 para cobertura y métricas de eventos, siempre con N, cobertura y benchmark.

## 9. ¿Puede decidir aperturas o seguridad?
No. El estado operativo es una variable separada y está condicionado por viento, visibilidad, aludes, pisado, producción de nieve y criterios de estación. NIEVE no autoriza aperturas ni sustituye al equipo nivológico.

## 10. ¿Qué granularidad ofrece?
La resolución está limitada por observaciones, DEM, geometría y modelo. Un SWE CLMS de 5 km no se convierte en medida por pista. La predicción por tramo requiere geometría oficial y validación específica.

## 11. ¿Qué se contrata?
La implantación del MVP predictivo: integración de datos, motor multicapa, asimilación, calibración, backtest, panel/API y despliegue. Hitos y criterios de aceptación se fijan en la propuesta.

## 12. ¿Qué falta para puesta en producción?
Datos y licencias, series SAIH/AEMET completas, georreferenciación ERHIN, integración CLMS, motor multicapa, calibración empírica, backtest OOS, seguridad, monitorización, SLA y aprobación del cliente.

## 13. ¿Precio y contrato?
No existe tarifa aprobada en el repositorio. Precio, impuestos, calendario, responsabilidades, propiedad intelectual, soporte, SLA y revisión jurídica se completan en una propuesta específica.