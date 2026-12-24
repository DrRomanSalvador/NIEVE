# NIEVE — estado científico y guion de ejecución

**Corte:** 2026-12-24. El estado operativo se debe recalcular con el auditor; los valores de este documento son una fotografía, no una garantía de disponibilidad continua.

## Distinción obligatoria

- **Implementado:** existe código o un adaptador.
- **Verificado en ejecución:** se obtuvo un payload real, se validó, se persistió con procedencia y se puede auditar.
- **Validado científicamente:** el modelo superó una evaluación independiente, temporalmente bloqueada y reproducible para un ámbito declarado.

No son estados intercambiables.

## Integración existente y límites constatados

| Área | Qué existe | Qué no demuestra |
|---|---|---|
| MET Norway | Forecasts de Formigal y Panticosa persistidos; 91 pasos por resort en la última captura; licencia CC BY 4.0 registrada. | No son observaciones ni dos modelos independientes: el proveedor declara ECMWF HRES; resolución aproximada 9 km y topografía global. |
| ECMWF Open Data | 6 ejecuciones persistidas (4 IFS, 2 AIFS single) y 1.116 valores en el corte de base de datos. | No prueba cobertura completa de variables/miembros ni skill local; no hay observaciones normalizadas emparejadas. |
| AEMET montaña | Feed de predicción de montaña consultado y cinco días extraídos en la última captura. | No es una medición por pista ni un archivo de hindcast completo. |
| AEMET estaciones | Estaciones 9445L y 9451F identificadas en el código/catálogo. | En el corte de ejecución no había observaciones normalizadas; la clave API no estaba configurada en Render. |
| CHE-SAIH / ERHIN | Conectores, inventarios y productos semanales. | SAIH devolvió cero medidas disponibles; inventario GIS e informes agregados no sustituyen series instrumentales brutas. |
| Parte público Aramón | Feed consultado con cuatro registros en la captura. | No es ground truth independiente hasta fijar semántica, timestamp de publicación, cobertura histórica y derechos de uso. |
| Aragón CAAML | Adaptador y parser CAAML implementados. | El endpoint consultado devolvió HTTP 404; no había boletín persistido. Un boletín regional tampoco es un inventario de aludes ocurridos. |
| ICE Aragón / Copernicus | Descubrimiento de servicios y escenas. | Descubrir un catálogo no equivale a descargar/procesar un DEM o un raster de nieve con CRS, QA, máscara y hash. |
| NOAA CPC AO/NAO/PNA | PR #302 fusionada; parser/descargador CSV llamado desde `run_continuous_cycle()` y persistencia JSONB verificada en Neon (AO, NAO y PNA; última fecha común 22-12-2026; SHA-256 por serie). No existe tabla SQL normalizada por día; la rama PR #309 añade cooldown persistido de 24 h, aún no fusionado/desplegado. Son índices troposféricos, no mediciones del vórtice estratosférico. |
| NOAA GFS 10 hPa | Decoder ecCodes, cálculo zonal global, validación de cobertura y tablas PostgreSQL. | En el último intento NOMADS devolvió HTML en vez de GRIB; cero ejecuciones/valores persistidos. No es fuente operativa hasta una descarga y persistencia reales. |
| Modelo de nieve multicapa | Prototipo físico aislado, con balance de masa conservativo y pruebas. | No es Crocus/SNOWPACK completo ni está calibrado localmente; no se usa como predictor validado. |

## Validación estadística: situación real

El último informe independiente del repositorio (17-12-2026) devuelve **NO_EVALUABLE, N=0**. No había registro de estaciones suficiente, observaciones independientes ni forecast archivado compatible. Por tanto, MAE, RMSE, Brier, CRPS, precisión/recall de aludes y calibración para el piloto siguen siendo N/D. Los valores sintéticos de tests solo prueban funciones, nunca skill.

## Guion de ejecución obligatorio

1. **Proveniencia y licencias:** fuente, producto, versión, atribución, licencia/uso comercial, URL, hash, retrieved-at, issue-time, valid-time, unidades, soporte espacial/temporal y QC.
2. **Datos meteorológicos y nivológicos reales:** obtener AEMET, CHE-SAIH y ERHIN con credenciales/acceso oficial; validar estación, instrumento, cota, datum, frecuencia, variables y faltantes.
3. **Archivo de forecasts:** guardar cada ciclo antes de su validez, con modelo, miembro, issue-time, lead, grid y hash; no mezclar forecast con reanálisis ni proveedores que distribuyen el mismo modelo como si fueran independientes.
4. **Terreno:** descargar DEM y geometría autorizada; derivar elevación, pendiente, orientación y curvatura reproduciblemente.
5. **Emparejamiento:** construir pares forecast-observación con soporte y tolerancias preinscritas; excluir leakage y reportar N/cobertura/missingness.
6. **Baselines:** comparar en los mismos casos persistencia, climatología, forecast bruto y NIEVE.
7. **Hindcast/calibración:** rolling-origin temporal, holdout espacial por estación/sector/terreno, intervalos de confianza, Brier/CRPS, reliability, discriminación y ablation.
8. **Aludes:** obtener inventario verificado de eventos y controles, ubicación/trayectoria, fecha/hora, tamaño/tipo, cota/aspecto/pendiente, observaciones de nieve y forecast archivado anterior al evento. Boletines regionales no bastan.
9. **Nevadas extremas:** fijar umbrales antes del análisis; incluir Filomena y eventos recientes; corregir undercatch de precipitación sólida; validar acumulación/SWE y probabilidades de ensemble contra estaciones independientes.
10. **Vórtice polar:** verificar 10/50/100 hPa, viento zonal 60N/10 hPa, ondas 1/2, polar-cap, definición formal SSW y teleconexiones; probar retardos y valor incremental en hindcasts bloqueados. Una ruptura del vórtice no implica automáticamente una Filomena en el Pirineo.
11. **Liberación:** no etiquetar CALIBRATED, SEALED_OOS ni VALIDATED_FOR_SCOPE hasta superar todos los gates y conservar artefactos reproducibles.

## Auditoría ejecutable

Desde `backend/`, con `DATABASE_URL` configurada:

```bash
python -m app.scientific_readiness --output ../artifacts/scientific-readiness.json
```

El auditor es de solo lectura y devuelve código de salida 2 mientras la validación científica siga bloqueada. No modifica datos ni convierte ausencia en cero. El plan estructurado está en `docs/agent/SCIENTIFIC_EXECUTION_PLAN.json`.

## Limpieza

No se borran observaciones, informes históricos, raw payloads ni filas de base de datos como “limpieza”. Los artefactos duplicados se retiran únicamente tras demostrar que no tienen referencias en código, workflows, despliegues o documentación. El YAML de fuentes del 17-12 y el JSON del 24-12 no se eliminan todavía: falta completar esa auditoría de referencias.
