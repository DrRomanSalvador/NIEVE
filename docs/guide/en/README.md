# NIEVE Guide — English

**Editorial status:** machine-translated draft; no human review recorded.

## 1. Getting started
Open the NIEVE viewer. Select Formigal or Panticosa. Check the network banner, persistence status and experimental disclaimer. Select a source and horizon before interpreting any output. Demonstration mode must display EXAMPLE – NOT REAL.

## 2. Reading the viewer and map
The catalogue lists pistes in the model domain. The map may only draw geometries whose provenance and publication status are recorded. The current API returns an empty GeoJSON FeatureCollection with meta.status=no_geometry until an accepted geometry dataset exists. Do not add hand-drawn or synthetic lines.

## 3. Screening levels and what they do NOT mean
Screening levels are internal categories for organizing review of signals. They are not piste conditions, operational decisions, official observations or instructions. Do not infer a piste condition from a colour, probability or model output.

## 4. Data and limitations
Evidence classes: MODELADO, SATELITE, MEDIDA_ESTACION_PUBLICA, MEDIDA_ESTACION_CLIENTE, OSM and FIXTURE. Keep them separate. A weather forecast is not a station measurement. A sector observation is not an individual-piste measurement. GPS describes a route; it does not measure snow depth or density. A DEM describes terrain elevation, not the snow surface. Sentinel-1/2 does not by itself provide calibrated snow depth.

Every publishable geometry must carry provenance, license, fetched_at, sha256, geometry_status and positional_accuracy_m. Publish positional accuracy only when a traceable source quantifies it. Otherwise mark it absent or unverified.

## 5. Status messages
- loading: request in progress.
- no_geometry: no accepted geometry is available.
- no_data: no sector time series is published.
- error: request failed.
- demonstration: synthetic content marked EXAMPLE – NOT REAL.
- offline: no network; display the age of any cached snapshot.
- /ready reports persistence readiness, not resort operational availability.

## 6. Export
GeoJSON and PNG exports must retain attribution, licence, retrieval date, hash and disclaimer. Do not export an image without provenance metadata. An empty collection must remain empty; do not add filler geometry.

## 7. Shadow-mode pilot protocol for resort staff
1. Define sectors, responsible staff and the pilot period in writing.
2. Agree which independent measurements may be shared, including units, instrument, UTC time and location.
3. Record the source and uncertainty of every measurement.
4. Keep the system in shadow mode; do not change operating procedures.
5. Compare outputs with independent observations and record discrepancies.
6. Mark any source without sufficient traceability as absent.
7. Close the period with a report on coverage, limitations and missing data.

## 8. Operator guide
One-command local demonstration: scripts/demo.sh. Synthetic mode is selected with DATA_MODE=demo and does not represent real observations. Check GET /health and GET /ready. The latter reports persistence readiness only. Schema changes must use the migration workflow, not user requests. Do not run write tests in production.

## 9. Technical buyer FAQ (15 questions)
1. **What does the product cover?** An experimental viewer and API contracts for evidence layers and screening outputs; it is not an official operations system.
2. **Which resorts are in scope?** Formigal and Panticosa are treated as separate domains.
3. **Are piste geometries available?** The API returns an empty collection until an approved, traceable dataset exists.
4. **Where does geometry come from?** Provenance must be declared per feature; OSM requires attribution and ODbL compliance.
5. **Is OSM geometry official resort cartography?** No. It is community mapping and must be labelled accordingly.
6. **What does positional_accuracy_m mean?** Documented positional uncertainty; it must not be inferred from map resolution.
7. **Do satellite images measure snow depth?** Not without independent calibration and a documented method.
8. **Does a GPS track establish piste conditions?** No. It describes movement and location, not snow conditions.
9. **Does a sector measurement represent every piste?** No. Its spatial scope must be preserved.
10. **What does a 24h or 7d horizon mean?** A time window in the output contract; it does not imply a complete hourly series.
11. **Are colours instructions?** No. They represent categories or model outputs.
12. **What does /ready report?** Whether persistence is ready for operations that require it.
13. **What does HTTP 503 mean?** The requested operation cannot continue in the current state; inspect the technical detail without assuming an unstated cause.
14. **Does it work offline?** The PWA can retain the shell and cached API responses; it must display snapshot age. Map tiles remain unavailable until a local PMTiles asset is packaged.
15. **How is data checked?** Through provenance, licence, capture date, hash, quality controls and documented independent comparison.

## 10. Glossary
- MODELADO: output calculated by a rule or model.
- SATELITE: orbital-sensor product with product, date, bands and masks identified.
- MEDIDA_ESTACION_PUBLICA: measurement published by an identified operator or public source.
- MEDIDA_ESTACION_CLIENTE: measurement supplied by the client resort with protocol and responsible owner.
- OSM: OpenStreetMap community data under ODbL.
- FIXTURE: synthetic test data, not real data.
- Shadow mode: parallel operation without intervening in resort operations.
- Snapshot: immutable capture of inputs and their provenance.

## 11. API and OpenAPI
OpenAPI is generated from the FastAPI application in CI. Map endpoints:
- GET /api/v1/map/config
- GET /api/v1/map/pistes?resort=formigal|panticosa
- GET /api/v1/map/sectors?horizon=24h|48h|72h|7d|14d

Geometry and sector responses use GeoJSON FeatureCollection. Consult /openapi.json for the schema generated by the deployed version.
