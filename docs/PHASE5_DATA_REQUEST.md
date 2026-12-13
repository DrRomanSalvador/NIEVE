# Fase 5 — solicitud de datos a la estación

**Estado actual:** GPS/DEM/Sentinel/mediciones de campo no integrados. Esta especificación define entradas requeridas; no afirma que los datos existan o hayan sido recibidos.

## 1. Geometría autorizada por pista
Formato preferente: GeoJSON FeatureCollection o GPX por pista. KML aceptable si se acompaña de conversión reproducible.

Campos obligatorios:
- piste_id: identificador estable que pueda vincularse con el catálogo NIEVE.
- official_name, resort_id, sector y dificultad oficial vigente.
- Geometría LineString, sin geometrías multiparte ambiguas.
- CRS declarado; preferente EPSG:4326 para intercambio.
- Fecha de levantamiento, fecha de vigencia, responsable/fuente y versión.
- Licencia o autorización de uso y redistribución.
- Método de captura, precisión horizontal estimada y unidades.

Validación: geometría no vacía, coordenadas finitas, longitud/latitud dentro de rango, CRS explícito, topología válida, ausencia de duplicados y correspondencia inequívoca con piste_id. No aceptar una coincidencia por nombre como asociación definitiva.

## 2. Observaciones de nieve y campo
Entregar CSV UTF-8 o Parquet con una fila por medición y punto de muestreo. Campos mínimos:

| Campo | Tipo/unidad | Obligatorio |
|---|---|---|
| observation_id | identificador único | Sí |
| piste_id | catálogo estable | Sí |
| sample_site_id | punto estable | Sí |
| observed_at | ISO 8601 con zona horaria, preferible UTC | Sí |
| latitude, longitude | grados decimales WGS84 | Sí |
| snow_depth_cm | cm | Sí, si se mide espesor |
| snow_density_kg_m3 | kg/m³ | Si se mide densidad |
| liquid_water_content | % volumen o fracción volumétrica; declarar escala | Si se mide |
| swe_mm | mm equivalente agua | Si se mide directamente |
| measurement_method | método/instrumento/protocolo | Sí |
| instrument_id | identificador/calibración | Cuando aplique |
| uncertainty | valor y unidad por variable | Cuando esté disponible |
| quality_flag | accepted/suspect/rejected/unchecked | Sí |
| operator_or_source | entidad responsable | Sí |

Las fechas deben representar la hora real de observación, no la fecha de carga. Especificar zona horaria, frecuencia, cambios de instrumento, calibraciones y datos corregidos. Entregar también perfiles verticales por capas si existen: profundidad de cada interfaz, densidad y contenido de agua líquida por capa.

No convertir densidad, humedad o espesor entre sí mediante supuestos no validados. La porosidad solo se aceptará como dato calibrado si se entrega el método, el instrumento, la ecuación aplicada, las densidades de referencia, la incertidumbre y la validación independiente.

## 3. Registros operativos para evaluar acuerdo
Para cada pista y periodo:
- estado oficial (abierta, cerrada, parcialmente abierta o no disponible);
- intervalos de vigencia con timestamps y zona horaria;
- causa/código de cierre si puede compartirse;
- trabajos de pisado, producción de nieve u otras intervenciones relevantes, con fecha/hora;
- fuente oficial y responsable del registro.

Estos datos se usarán para contextualizar discrepancias, no para entrenar o calibrar sin acuerdo explícito.

## 4. Meteorología local
Si está disponible, aportar temperatura, precipitación, lluvia, nieve nueva, viento, radiación y humedad con estación/sensor, coordenadas, altura, frecuencia, unidades, timestamps, calibración, huecos y flags de calidad. Distinguir observación de estación de previsión de proveedor.

## 5. DEM y datos satelitales — fuentes candidatas, no integradas
- **IGN/CNIG:** Modelos Digitales de Elevaciones de España y servicios IDEE/IGN. Verificar producto descargable, resolución, datum vertical, licencia y cobertura exacta antes de usarlo. Geoportal: https://www.ign.es/web/ign/portal/ide-area-nodo-ide-ign
- **Copernicus DEM:** GLO-30/GLO-90 como modelos de superficie; revisar disponibilidad, resolución, datum, versión y condiciones de acceso/licencia. No asumir que DSM equivale a DTM de terreno desnudo. https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM
- **Sentinel-1:** productos SAR GRD/SLC del programa Copernicus; validar órbita, polarización, geometría, calibración, corrección radiométrica, terrain correction y máscaras antes de derivar indicadores.
- **Sentinel-2:** productos ópticos L1C/L2A; validar nubosidad, sombra, nieve, resolución de bandas, máscara de calidad y fecha de adquisición.
- Acceso/visores públicos Sentinel en España: Plan Nacional de Teledetección https://pnt.ign.es/

**Estado de todos los anteriores: NO INTEGRADOS.** La existencia de un catálogo o servicio público no demuestra que se haya descargado, procesado, calibrado o integrado un producto para Formigal/Panticosa.

## 6. Esquema de ingesta propuesto
Cada lote debe incluir un manifiesto con:
- dataset_id, source_id, source_version, created_at, license_or_terms, coverage, crs, units, time_zone, file_sha256, schema_version.
- Ficheros originales inmutables y un registro de transformaciones.
- Identificadores estables para pista, punto de muestreo y observación.
- Unidades normalizadas sin descartar el valor original.

Ejemplo orientativo de observación (valores ficticios para ilustrar el esquema; no importar):
    {
      "observation_id": "station-defined-id",
      "piste_id": "catalogue-id",
      "sample_site_id": "site-id",
      "observed_at": "2026-02-14T09:30:00Z",
      "latitude": 42.77,
      "longitude": -0.36,
      "snow_depth_cm": 84.0,
      "snow_density_kg_m3": 260.0,
      "liquid_water_content": 0.03,
      "liquid_water_content_unit": "m3/m3",
      "measurement_method": "station-protocol",
      "quality_flag": "unchecked"
    }

## 7. Puertas de aceptación antes de modelar
1. Verificar licencia, procedencia, integridad y SHA-256 de cada fichero.
2. Validar CRS, geometría, fechas, unidades, duplicados, valores fuera de rango y huecos.
3. Confirmar emparejamiento inequívoco de piste_id y sample_site_id.
4. Revisar calidad y calibración de instrumentos con el proveedor de datos.
5. Congelar un conjunto de referencia independiente y un protocolo de evaluación temporal.
6. No derivar SWE, densidad, porosidad, espesor, apertura ni riesgo a partir de píxeles o geometrías sin calibración y validación de campo.

**Hasta superar estas puertas, las capas geoespaciales y de campo permanecerán etiquetadas AUSENTE / NO VERIFICADO y fuera de las salidas operativas.**
