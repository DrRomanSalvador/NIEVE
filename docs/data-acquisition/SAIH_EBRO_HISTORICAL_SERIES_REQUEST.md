# SAIH Ebro — solicitud de series históricas de telenivómetros

Estado: especificación de adquisición. **No acredita que los datos hayan sido solicitados, recibidos ni integrados.**

## Destinatario y canal

Confederación Hidrográfica del Ebro (CHE), a través del servicio oficial SAIH Ebro / «Datos a la carta».

Portal de gráficas: https://www.saihebro.com/datos/graficas  
Información CHE sobre consulta de históricos: https://chebro.es/es/web/guest/preguntas-frecuentes

La CHE indica que los datos históricos se solicitan desde el portal SAIH, previa alta de usuario, seleccionando estación, años y tipo de dato. La CHE publica un plazo orientativo de cuatro días laborables para remitir los datos a la carta. El portal ofrece datos quinceminutales del último año; los anteriores deben solicitarse.

## Estaciones solicitadas

| Código | Estación | Red |
|---|---|---|
| N003 | Canal Roya | SAIH Ebro — telenivómetro |
| N004 | Bachimaña | SAIH Ebro — telenivómetro |

## Alcance temporal y señales

Solicitar la serie quinceminutal completa desde el primer registro disponible de cada señal hasta la fecha de extracción, incluyendo todas las señales que el SAIH tenga disponibles para ambas estaciones. Prioridad de variables:

- Altura/espesor de nieve (con unidad y resolución originales).
- Equivalente en agua de la nieve (SWE), con unidad original.
- Temperatura ambiente.
- Presión atmosférica.
- Cualquier otra señal asociada a esos telenivómetros.

Solicitar los ficheros originales descargables y, si es posible, CSV o formato tabular abierto sin pérdida de precisión. No solicitar únicamente gráficas ni resúmenes estadísticos.

## Metadatos y calidad requeridos

Para cada estación y señal, solicitar:

- Identificador, nombre, coordenadas, sistema de referencia, altitud y cambios históricos de ubicación.
- Identificador y descripción de la señal, unidad, precisión, frecuencia nominal y reglas de agregación.
- Zona horaria y convención temporal; aclarar si las marcas temporales representan inicio, fin o instante de lectura.
- Banderas de calidad originales, códigos y significado; distinguir dato provisional, validado, corregido, estimado, ausente y rechazado.
- Periodos sin transmisión, incidencias, mantenimiento, recalibraciones, sustituciones y cambios de sensor.
- Fecha de extracción, fecha de última revisión y estado de validación oficial.
- Condiciones de reutilización, atribución y redistribución, especialmente para uso comercial.

Si la CHE no puede proporcionar alguna variable, periodo o metadato, solicitar que identifique expresamente la ausencia y su causa, sin completar huecos.

## Texto de solicitud

Solicito acceso y descarga de las series históricas quinceminutales originales de los telenivómetros SAIH Ebro N003 (Canal Roya) y N004 (Bachimaña), desde el inicio de registro disponible hasta la fecha de extracción, para todas las señales disponibles y, en particular, altura de nieve y equivalente en agua de la nieve (SWE).

La solicitud incluye los ficheros de datos originales y sus metadatos, unidades, zona horaria, banderas y documentación de calidad, incidencias y cambios de sensor/ubicación, así como la identificación de los periodos sin datos y las condiciones de reutilización. Solicito que se indique qué registros son provisionales y cuáles han sido revisados y validados por el Servicio de Hidrología de la CHE.

Agradecería que los datos se facilitaran en CSV o en el formato tabular original descargable, preservando la resolución temporal y la precisión numérica, sin sustituir la serie por agregados diarios, mensuales o anuales.

## Reglas de incorporación a NIEVE

1. Conservar cada fichero recibido sin modificación en almacenamiento persistente, con SHA-256, tamaño, fecha de recepción, URL/canal de origen y metadatos de solicitud.
2. Mantener el dato fuente original separado de cualquier normalización, conversión de unidades, corrección o imputación.
3. No convertir ausencias en cero ni interpolar huecos en la capa de observaciones originales.
4. Mantener la marca provisional/no validado cuando así lo indique CHE. No presentar datos provisionales como oficiales.
5. Validar formato, duplicados, orden temporal, frecuencia, unidades, rangos físicos y banderas; toda exclusión debe quedar trazable.
6. No atribuir una medición puntual de estación a una pista concreta. La estación constituye evidencia de campo independiente en su emplazamiento, no espesor real por pista.
7. No usar estadísticos diarios/mensuales/anuales como observaciones quinceminutales ni como pares temporales de calibración.
8. No habilitar calibración ni backtest hasta completar auditoría de cobertura, calidad, cambios de sensor y sincronización temporal.

## Bloqueo actual

No hay ficheros históricos quinceminutales oficiales recibidos en el repositorio. Los JSON de resúmenes existentes están etiquetados como `SUMMARY_ONLY_NO_RAW_TIME_SERIES` y no sustituyen las series originales. La implementación del importador debe ajustarse al esquema real de los ficheros que entregue CHE; no se debe inventar un formato de entrada.

## Automated access status (2026-12-17)

A read-only GitHub Actions probe attempted the public historical graph page and the N003/N004 telenivometer pages. The page requests produced no parseable HTTP status, page title, scripts, forms or candidate historical-data endpoints. The live telenivometer probe returned `UNAVAILABLE` for both N003 and N004, with zero observations and zero historical statistics. This does not prove the portal has no historical data; it means the current automated path has not retrieved it.

No `SAIH_EBRO_API_KEY` is configured in the Railway service. The SAIH Open Data API must not be called with guessed credentials or signal identifiers. Once CHE authorizes the API key, store it as a Railway secret and configure the verified signal IDs. Do not send the key in chat or commit it to GitHub.

The public portal describes daily/monthly/yearly historical statistics and limits public 15-minute raw records to the latest 365 days. Older high-frequency series remain subject to the formal historical-data request described above. No historical observations have been fabricated or inferred from the annual summary file.
