# DATA REQUEST PACK — NIEVE independent validation dataset

**Request owner:** Román Iglesias Salvador, creator and claimant of original NIEVE works.  
**Purpose:** independent scientific evaluation of snow-state estimates for Formigal and Panticosa.  
**Status:** prepared for submission; **not sent**, no recipient has granted access or rights.  
**Minimum period requested:** five complete snow seasons, preferably the five most recent seasons for which quality-controlled observations exist.  
**Budget for this preparation:** 0,00 €.

## 1. Data specification

Preferred delivery: original CSV/Parquet plus data dictionary, station metadata and QA documentation. Preserve source files unchanged and provide SHA-256 checksums.

| Field | Required | Unit / format |
|---|---|---|
| observation_id | Yes | Stable unique identifier |
| station_id / sample_site_id | Yes | Stable source identifier |
| station_name | Yes | Original name |
| observed_at | Yes | ISO 8601 timestamp with timezone; actual measurement time |
| snow_depth | Yes, if measured | cm or original unit, explicitly declared |
| snow_density | Requested | kg/m³ or original unit |
| SWE | Requested | mm water equivalent or original unit |
| latitude / longitude / elevation | Yes | WGS84 decimal degrees; elevation metres and datum |
| quality_flag | Yes | Original flag plus its documented meaning |
| measurement_method / instrument_id | Yes | Protocol, sensor, calibration and changes |
| uncertainty | Requested | Value and unit per variable, where available |
| source_file / source_record | Yes | Provenance pointer |
| missingness / maintenance | Yes | Sensor outages, rejected/corrected periods, relocation |
| piste/sector relation | If available | Explicit identifier and method; no name-only inferred matching |

Do not derive SWE from depth or density, or density from depth/SWE, unless the provider supplies the original method, equation, uncertainty and validation. Missing values must remain missing; no zero filling or interpolation.

## 2. Intended use and rights requested

Please confirm in writing whether the provider grants NIEVE / Román Iglesias Salvador:

1. Access to receive and retain the dataset for internal scientific validation.
2. Permission to calculate aggregate evaluation metrics and derived model-performance reports.
3. Permission to use the dataset for a commercial pilot delivered to a named operator/customer, without disclosing raw records unless separately authorized.
4. Permission to store the data in access-controlled infrastructure and share necessary subsets with contracted processors, if applicable.
5. The required attribution, citation, disclaimer, retention, deletion and onward-sharing restrictions.
6. Whether derived model parameters, residuals and aggregate metrics may be retained after raw-data deletion.
7. Whether the provider permits publication of anonymised aggregate metrics.

**No permission is assumed.** Until written terms are received and reviewed, data remain BLOCKED from commercial ingestion and backtesting.

## 3. ERHIN / MITECO — request

**Suggested recipient:** Ministerio para la Transición Ecológica y el Reto Demográfico (MITECO), unit responsible for ERHIN / snow-resource evaluation. Use the official MITECO contact/registry channel published on its website; this pack does not invent an email address or named official.

**Subject:** Solicitud de series originales ERHIN de espesor, densidad y equivalente en agua de nieve para validación científica y piloto comercial

**Text:**

A la unidad responsable del programa ERHIN:

Solicito información sobre la disponibilidad de las series originales de observaciones nivológicas de ERHIN para estaciones y puntos de muestreo del Pirineo aragonés relevantes para Formigal y Panticosa, durante al menos cinco temporadas completas.

Solicito, cuando existan, las mediciones de espesor de nieve, densidad y equivalente en agua (SWE), con fecha y hora real de observación, identificador y coordenadas del punto, altitud y datum, método e instrumento, unidades, incertidumbre, banderas de calidad, incidencias, cambios de ubicación y periodos sin datos. Solicito los ficheros originales y su diccionario de datos, no únicamente mapas, resúmenes o agregados anuales.

El uso solicitado comprende validación científica interna independiente del modelo NIEVE y, si se autoriza expresamente, uso en un piloto comercial con un operador de estaciones. No se publicarán ni redistribuirán datos brutos sin autorización específica.

Ruego indiquen la licencia o condiciones aplicables a cada serie y producto, si permiten uso comercial, generación y conservación de métricas agregadas y derivados, la atribución exigida, límites de almacenamiento/retención y condiciones para compartir con un cliente piloto. Si el uso comercial no está permitido, agradeceré que se indique si existe una modalidad de licencia o autorización específica.

No se presupone que la licencia de cartografía de localización ERHIN se extienda a las series brutas de campo o telemetría.

Atentamente,  
Román Iglesias Salvador

## 4. CHE-SAIH Ebro — request

**Suggested recipient:** Confederación Hidrográfica del Ebro (CHE), unidad SAIH / Servicio de Hidrología. Use the official CHE registry or SAIH historical-data request channel; no email is invented.

**Subject:** Solicitud de series históricas originales de telenivómetros N003 Canal Roya y N004 Bachimaña y autorización de validación comercial

**Text:**

A la Confederación Hidrográfica del Ebro:

Solicito las series históricas originales disponibles para los telenivómetros N003 (Canal Roya) y N004 (Bachimaña), desde el primer registro disponible y cubriendo al menos cinco temporadas completas cuando la continuidad de los sensores lo permita.

Solicito especialmente altura/espesor de nieve y equivalente en agua de nieve (SWE), así como densidad si se mide. Para cada señal, solicito unidad y precisión originales, frecuencia de muestreo, timestamp real y zona horaria, identificador y coordenadas de estación, altitud/datum, método e instrumento, banderas de calidad, calibraciones, sustituciones, incidencias y periodos sin transmisión. Ruego se faciliten ficheros tabulares originales y diccionario de datos, preservando la resolución y precisión; no únicamente gráficas o resúmenes diarios/anuales.

El uso solicitado es validación interna independiente del modelo NIEVE y uso de resultados agregados en un piloto comercial. Solicito confirmación expresa de si se permite ese uso comercial, el almacenamiento de originales, el cálculo y conservación de métricas y derivados, la atribución, la redistribución limitada a un cliente piloto y cualquier condición económica o técnica.

Si alguna variable, estación o periodo no existe, solicito que se indique expresamente, sin interpolación ni sustitución por cero.

Atentamente,  
Román Iglesias Salvador

## 5. Aramón — request

**Suggested recipient:** Aramón, departamento responsable de datos/tecnología, operaciones y/o legal/compliance. Use its official contact channel; no email is invented.

**Subject:** Solicitud de autorización y dataset histórico nivológico-operativo para piloto de validación NIEVE

**Text:**

A la atención de Aramón:

Estoy preparando un piloto de NIEVE para Formigal y Panticosa, orientado a consolidar información meteorológica y nivológica trazable y a evaluar, sin sustituir decisiones operativas, modelos experimentales de evolución del manto.

Solicito valorar la entrega de un dataset histórico de al menos cinco temporadas que incluya, cuando existan: espesor de nieve, densidad, SWE, fecha/hora de observación, estación/punto/sector, calidad y método de medida; meteorología observada; trabajos de pisado y producción de nieve; y estados oficiales de pistas/remontes con intervalos de vigencia. Se solicitan ficheros originales, unidades, diccionario, metadatos, identificadores y QA.

Solicito autorización escrita para: (a) validación científica interna independiente; (b) integración y uso durante un piloto comercial para Aramón; (c) almacenamiento en infraestructura controlada; (d) cálculo de métricas y derivados; y (e) mostrar al cliente autorizado los resultados y procedencia. La autorización deberá especificar si se permiten datos brutos, extractos, mapas, geometrías, imágenes/webcams, estados operativos y derivados, y las atribuciones, restricciones, plazos de retención, borrado y sublicencias aplicables.

No se ha extraído ni integrado contenido de Aramón. Hasta recibir autorización escrita, NIEVE solo enlazará las páginas oficiales y no copiará ni redistribuirá su contenido.

Atentamente,  
Román Iglesias Salvador

## 6. Intake and acceptance checklist

- [ ] Written licence/permission for validation and commercial pilot.
- [ ] Five seasons or explicit statement of available shorter coverage.
- [ ] Original files, checksums and data dictionary.
- [ ] Station/site identifiers and coordinates/altitude.
- [ ] Units, timestamps, timezone and temporal sampling.
- [ ] Depth, density and SWE semantics kept separate.
- [ ] QA flags, calibration, uncertainty and maintenance history.
- [ ] Independent source confirmation; no target leakage.
- [ ] Rights and attribution recorded per file/product.
- [ ] Data minimisation, retention and deletion agreed.

## 7. Data not accepted as independent ground truth

- Reanalysis (ERA5-Land/CERRA) used as model input or context.
- Forecast products from the same model/provider being evaluated.
- Annual aggregates where the target is daily/hourly depth.
- Satellite fractional snow cover as a substitute for snow depth or SWE.
- Unlicensed customer/third-party extracts.
- Values inferred from webcams, piste status, maps or nearby stations without a validated matching protocol.
