# NivoFusion-Pyrenees — MVP comercial 0.6.1

**Release de referencia:** `ea3f7ad4ed76ebca1d247072a49c23a553f4fdc2`  
**Despliegue Railway:** `c9a2016c-cd3b-4ee9-b811-5c350b636558`  
**Estado de despliegue observado:** SUCCESS · producción · SFO · NIEVE 1/1 ONLINE.  
**CI de referencia:** workflow `#900` (`49176444191`), 7/7 jobs SUCCESS; pytest 173 passed, 10 skipped, 8 warnings; browser E2E 2 passed.

## Qué puede demostrarse hoy

- Visor Leaflet con ortofoto IGN/PNOA y capa de geometrías comunitarias OpenStreetMap (OSM).
- Catálogo Copernicus STAC para descubrir metadatos de Sentinel-1 GRD y Sentinel-2 L2A.
- Análisis en memoria de tracks GNSS GPX, GeoJSON y CSV; DEM GeoTIFF/COG con CRS, unidades, datum vertical, identificador y NoData declarados.
- Procesamiento en memoria de Sentinel-1 RTC VV/VH y Sentinel-2 B03/B11/SCL, sujeto a contratos de metadatos y máscaras.
- Cinco horizontes del modelo: 24 h, 48 h, 72 h, 7 d y 14 d; selector, scrubber y reproducción.
- Procedencia meteorológica y referencias snapshot/capture visibles cuando están presentes en la respuesta.

## Qué no debe presentarse como validado

- Las geometrías OSM son cartografía comunitaria; no son trazados oficiales ni certificados por la estación.
- El track GNSS aportado se valida frente al esquema; el origen no queda autenticado.
- Un catálogo STAC no implica descarga ni procesamiento de píxeles. La huella Sentinel-2 no representa profundidad de nieve.
- Sentinel-1 VV/VH no se transforma en clasificación de nieve húmeda, estabilidad o seguridad.
- NDSI/SCL de Sentinel-2 no es espesor, densidad ni porosidad.
- Las salidas del modelo son [MODELADO], no mediciones ni probabilidades calibradas en campo.
- No se ha acreditado en esta versión un conjunto real de GPX/DEM/Sentinel o mediciones de Formigal aportado por el operador. La calibración independiente de campo sigue [AUSENTE / NO VERIFICADO].
- Los ficheros cargados se procesan en memoria; no se persisten ni se incorporan automáticamente al motor.

## Demostración guiada

En el visor, usar **Cargar caso de ejemplo FIXTURE** para superponer un track y una huella ráster ilustrativos. La interfaz los etiqueta como `FIXTURE / DEMO NO VERIFICADO EN CAMPO`. No son datos de estación, no contienen un GeoTIFF ni píxeles satelitales reales, no ejecutan procesamiento científico y no escriben en PostgreSQL. Retirar el ejemplo con **Retirar ejemplo** antes de presentar datos aportados por un cliente.

## Contrato de piloto

- Estación/operador: [POR COMPLETAR CON EL CLIENTE]
- Alcance geográfico y pistas: [POR COMPLETAR CON EL CLIENTE]
- Datos y formatos que aportará el cliente: [POR COMPLETAR CON EL CLIENTE]
- Responsable técnico y responsable de estación: [POR COMPLETAR CON EL CLIENTE]
- Calendario, hitos y criterios de aceptación: [POR COMPLETAR CON EL CLIENTE]
- Precio, impuestos y condiciones de pago: [POR COMPLETAR CON EL CLIENTE]
- Protocolo de calibración y validación de campo: [POR COMPLETAR CON EL CLIENTE]
- Tratamiento de datos, licencias, responsabilidad y contrato: [REVISIÓN JURÍDICA PENDIENTE]

## Endpoints de demostración

- `GET /api/health`
- `GET /ready`
- `GET /api/pistes?resort=formigal`
- `GET /api/predictions/for-001`
- `GET /api/alerts?resort=formigal`
- `GET /api/geospatial/pistes?resort=formigal`
- `GET /api/geospatial/satellite/catalogue?resort=formigal`
- `POST /api/geospatial/track/analyse`
- `POST /api/geospatial/sentinel1/analyse`
- `POST /api/geospatial/sentinel2/analyse`

La disponibilidad de fuentes externas (OSM/Copernicus) depende de sus servicios y puede devolver errores transitorios. No interpretar un error de proveedor como un resultado científico negativo.

## Comprobaciones de solo lectura

```bash
BASE_URL="https://nieve-production.up.railway.app"
curl -fsS "$BASE_URL/api/health"
curl -fsS "$BASE_URL/ready"
curl -fsS "$BASE_URL/api/pistes?resort=formigal"
curl -fsS "$BASE_URL/api/geospatial/pistes?resort=formigal"
curl -fsS "$BASE_URL/api/geospatial/satellite/catalogue?resort=formigal"
```

Para análisis de ficheros, usar los formularios del visor o los endpoints POST indicados. No ejecutar pruebas de escritura ni de inyección de fallos sobre la base de producción.

## Etiquetado de evidencia

- `[VERIFICADO]`: código, CI, despliegue, respuesta de endpoint o dato de origen comprobado con evidencia.
- `[MODELADO]`: estimación calculada por el motor; no equivale a observación.
- `[AUSENTE / NO VERIFICADO]`: dato real, calibración, autenticación de origen o resultado de ejecución que no se ha comprobado.

**Estado comercial:** MVP demostrable como visor y pipeline geoespacial experimental. No presentar como sistema de apertura de pistas, medición nivológica calibrada ni producto validado operacionalmente.
