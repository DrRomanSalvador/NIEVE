# NIEVE — MVP de plataforma predictiva de nieve

**Producto:** plataforma predictiva de evolución del manto nivoso y apoyo a decisiones de explotación de montaña.  
**Estado:** MVP preoperacional. Componentes de datos/modelado integrados; motor físico-estadístico completo pendiente de implementación y validación.  
**Ámbito objetivo:** Formigal y Panticosa; granularidad por cota/sector y por tramo de pista solo con geometría oficial y validación espacial suficiente.

## Propuesta de valor
NIEVE unifica cinco capas: observaciones meteorológicas/nivológicas, previsión multimodelo y ensembles, teledetección satelital, topografía oficial y modelo físico-estadístico del manto. Preserva procedencia, escala, frescura, incertidumbre y estado de validación. El objetivo es anticipar la evolución de SWE, espesor, densidad y cobertura, con escenarios y abstención cuando los datos no sostienen una estimación.

La oferta comercial es la **implantación y puesta en servicio de un MVP predictivo**, con entregables de integración, modelización, calibración, backtest y despliegue. No se limita a consulta de datos en modo sombra. Cada capacidad pasa sus gates técnicos y científicos antes de habilitarse para uso operativo.

## Capacidades y evidencia disponible

| Componente | Evidencia actual | Estado |
|---|---|---|
| Herramientas P0 | Escenarios editables, registro de decisión local y exportación JSON/CSV | Integrado; sin libro multiusuario servidor |
| ECMWF IFS/AIFS/ENS | Adaptador integrado; probe descargó 9 GRIB2 de 3 ciclos distintos separados 6 h | Integración técnica verificada; habilidad local/activación productiva pendientes |
| Sentinel-2 L2A COG | Tres escenas reales de un tile, dos con nubosidad alta | Cadena de adquisición/lectura probada; licencia/metadata y validación pendientes |
| CNIG MDT05 | Consulta WCS y derivados de elevación, pendiente y orientación | Integrado; terreno desnudo, no geometría oficial de pistas |
| ERHIN 2013/14 | 44 registros, 22 sitios, 2 fechas; 38 MEASURED y 6 UNREAD | Dataset histórico real en repo; sin coordenadas; join GIS sin GML por robots.txt |
| SAIH Ebro N003/N004 | Fichas públicas con coordenadas, altura de nieve y SWE | Fuente identificada; series completas y QC pendientes de ingesta |
| MITECO ASTER/VAFN | Modelo distribuido y reportes semanales de SWE/VAFN | Referencia/modelo regional, no ground truth |
| Copernicus CLMS | SWE V1/V2 5 km, FSC 20 m, GFSC/WDS/SWS/SAR Wet Snow 60 m | Productos identificados; ingesta ráster pendiente |
| Aramón | Estado operativo individual de pistas y espesor agregado por sector | Etiquetas operativas; no espesor medido por pista |
| Calibradores estadísticos | Métricas, PAVA isotónica y corrección residual estratificada | Código integrado; fixtures, no ajuste empírico |
| Motor nivológico | Baseline experimental de una capa, no calibrado | Sustitución por motor multicapa pendiente (issue #109) |

## Entregables de implantación

1. **Datos y licencias:** conectores reproducibles para AEMET, SAIH, ERHIN/MITECO, CLMS, ECMWF y CNIG; inventario de cobertura, frescura, QC, términos y atribución.
2. **Topografía y unidad espacial:** DEM y geometrías oficiales autorizadas; segmentación por cota, pendiente, orientación y exposición, con trazabilidad de resolución.
3. **Motor físico multicapa:** balances conservativos de masa y energía, estados de hielo/agua líquida, metamorfismo, compactación, fusión, percolación y redistribución cuando sea identificable.
4. **Asimilación y calibración:** operadores y errores por tipo de observación; ajuste de parámetros físicos solo en train; calibración residual y probabilística versionada.
5. **Backtest temporal y espacial:** temporadas y estaciones holdout, nested CV, benchmarks, ablaciones y métricas por variable, cota, orientación, horizonte y temporada.
6. **Producto y despliegue:** panel/API con previsión, observación, estimación, incertidumbre, cobertura, procedencia, frescura, abstención, registro de decisiones y monitorización.

## Validación y aceptación
No se declara predictor validado hasta disponer de observaciones independientes de espesor/SWE con coordenadas, fecha, unidad, instrumento y QC; split temporal por temporada y espacial por estación/sector congelados; comparación con persistencia, climatología, ERA5-Land, ASTER/VAFN y NWP sin calibrar; métricas MAE, RMSE, bias, CRPS, Brier/BSS, fiabilidad, cobertura de intervalos y skill; y artefactos reproducibles con hashes.

## Límites actuales
- Railway está en DATA_MODE=demo; scheduler desactivado y previsión comercial no configurada. No hay forecast de nieve activo en producción.
- El motor actual es experimental y no calibrado; la arquitectura multicapa está diseñada, no implementada.
- No hay espesor medido en cada pista. Acceso público no implica derecho comercial; cada proveedor y producto requiere revisión de licencia y atribución antes de activación comercial. No se declara precisión científica sin backtest independiente; no se toman decisiones operativas de apertura ni seguridad. SAIH/ERHIN son puntos/campañas; Aramón publica estado por pista y espesor agregado por sector.
- No hay backtest OOS ni calibración empírica independiente completados.
- No se ofrece decisión automática de apertura/cierre, seguridad, estabilidad ni peligro de aludes.
- Los cuantiles del ensemble no son intervalos calibrados hasta superar validación.

## Condiciones comerciales
Contrato de implantación del MVP predictivo, con alcance, hitos y aceptación definidos en propuesta específica. Precio, calendario, impuestos, responsabilidades, SLA, tratamiento de datos, propiedad intelectual y soporte requieren aprobación y revisión jurídica; no existe tarifa aprobada en el repositorio. Derechos revisados por producto/proveedor.

## Línea de producto NieveOps

Se añade una línea de planificación operativa de demanda y recursos, diferenciada del motor nivológico. La rama de desarrollo incorpora un baseline histórico de mismo día de semana, cálculo de dotación/coste con estándares aportados por el cliente, prevalidación CSV sin persistencia, perfil de calidad de históricos y backtest cronológico expanding-window sin fuga temporal. La planificación excluye registros de la misma fecha o posteriores; el backtest está limitado a 5.000 filas por ejecución. No existe todavía forecast entrenado de afluencia, integración de datos privados Aramón, optimizador matemático de turnos ni optimizador de producción de nieve. La oferta piloto debe condicionarse a datos autorizados, validación temporal fuera de muestra, revisión de restricciones laborales y aprobación humana. No se afirma ahorro ni rendimiento específico de Aramón sin evaluación con sus datos.
