# NIEVE — Plataforma predictiva de nieve
## 1. La decisión necesita una representación física del manto
La nieve cambia por cota, orientación, radiación, viento, precipitación, compactación y fusión. Las fuentes existentes tienen escalas y errores distintos. NIEVE conserva esas diferencias y las integra en una cadena trazable.

## 2. Qué es NIEVE
Una plataforma preoperacional para integrar evidencia meteorológica/nival y desarrollar apoyo analítico. El predictor de evolución del manto aún no está calibrado ni validado con evaluación independiente; no se ofrece como forecast operativo.

## 3. Arquitectura objetivo de cinco capas
- Observaciones meteorológicas/nivológicas: AEMET, SAIH Ebro, ERHIN.
- Previsión multimodelo: ECMWF IFS/AIFS/ENS y ensembles.
- Satélite: Sentinel-1/2 y Copernicus CLMS.
- Terreno: CNIG MDT05 y geometría oficial autorizada.
- Modelo físico-estadístico: balance de masa/energía, asimilación, calibración y backtest.

## 4. Datos públicos localizados
- ECMWF: nueve GRIB2 de tres inicializaciones descargadas; el probe posterior repitió las mismas tres ya registradas en PR #93, por lo que no acredita dos ciclos adicionales.
- Sentinel-2: tres escenas L2A COG reales procesadas en un tile.
- ERHIN: 44 observaciones de campo, 22 sitios y dos campañas; 38 medidas y 6 UNREAD.
- SAIH Ebro: fichas/resúmenes N003 Canal Roya y N004 Bachimaña con altura/SWE; serie bruta histórica no ingerida.
- MITECO ASTER/VAFN e informes nivales semanales.
- Copernicus CLMS: SWE 5 km, FSC 20 m y productos de estado de nieve 60 m.
- CNIG MDT05: derivados topográficos integrados.

## 5. Motor físico y calibración
El motor objetivo representa el manto por capas, conserva masa y energía, resuelve fase hielo/líquido, fusión, recongelación, percolación y evolución de densidad. La asimilación utiliza operadores y errores específicos por observación. Los parámetros físicos se ajustan solo en train; una corrección residual jerárquica y calibración probabilística se evalúan sin leakage.

## 6. Entregables tras superar los gates de validación
Previsión por cota/sector y por tramo solo con geometría autorizada y resolución suficiente; estado observado frente a estimado; SWE, espesor, densidad y cobertura cuando cada variable tenga soporte; escenarios, cuantiles, intervalos calibrados solo tras validación; explicación de factores y registro de decisiones.

## 7. Cómo se valida
Backtest temporal leave-one-season-out y espacial leave-one-station/sector-out. Benchmarks: persistencia, climatología, ERA5-Land, ASTER/VAFN y NWP sin calibrar. Métricas: bias, MAE, RMSE, CRPS, Brier/BSS, fiabilidad, cobertura de intervalos, IoU/F1 de cobertura y skill por cota/horizonte. Los datos usados en asimilación no se reutilizan como test.

## 8. Implantación y aceptación
NieveOps está desplegado para planificación semanal basada en histórico/escenarios, validación CSV, calidad de datos y backtest baseline. La línea predictiva de nieve sigue en demo: no hay predictor multicapa calibrado, dataset coincidente ni backtest independiente. Los gates DATA_READY, PRECALIBRATION_BACKTESTED, CALIBRATED, SEALED_OOS_EVALUATED y VALIDATED_FOR_SCOPE no están superados. Panticosa no es evaluable como holdout predictivo con la evidencia actual. La propuesta admisible es una implantación/evaluación por hitos; no una venta de predictor terminado ni una promesa de ahorro, precisión o apertura automática. El endpoint gratuito de Open-Meteo actualmente integrado es solo para uso no comercial; cualquier piloto, demostración promocional o servicio empresarial requiere una licencia comercial de Open-Meteo y su endpoint de cliente, o una fuente meteorológica alternativa con derechos comerciales verificados. No se afirma que exista esa licencia hoy.