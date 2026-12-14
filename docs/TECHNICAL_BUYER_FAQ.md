# FAQ técnico para comprador — NIEVE

Las respuestas distinguen capacidad implementada, evidencia disponible y requisitos del piloto.

## 1. ¿Qué es NivoFusion-Pyrenees?
Un visor y motor experimental para organizar datos meteorológicos, catálogo sectorial, escenarios modelados y procedencia. [EVIDENCIA] backend/app/main.py; frontend/index.html; docs/COMMERCIAL_MVP_0.6.1.md.

## 2. ¿Qué se ofrece comercialmente?
Un piloto técnico de evaluación en modo sombra, con alcance, datos y entregables acordados con la estación. No se ofrece como sistema operativo ni predictor validado. [EVIDENCIA] docs/COMMERCIAL_MVP_0.6.1.md; docs/PILOT_AGREEMENT_DRAFT.md.

## 3. ¿Qué horizontes presenta?
24 h, 48 h, 72 h, 7 días y 14 días. Son horizontes discretos del modelo. [EVIDENCIA] backend/app/engine.py; frontend/app.js.

## 4. ¿Qué fuentes meteorológicas utiliza?
El código integra Open-Meteo y un modo sintético de demostración. La API gratuita de Open-Meteo está limitada a uso no comercial; para un piloto remunerado se necesita su plan comercial o una fuente alternativa licenciada. [EVIDENCIA] backend/app/weather.py; backend/app/main.py; https://open-meteo.com/en/terms; https://open-meteo.com/en/pricing.

## 5. ¿Hay una licencia comercial de Open-Meteo configurada?
No consta una suscripción comercial ni una clave en la configuración verificada del proyecto. No se debe asumir que el acceso gratuito permite un uso comercial. [EVIDENCIA] https://open-meteo.com/en/terms; https://open-meteo.com/en/pricing. [HUECO] Confirmación de contrato/clave del proveedor.

## 6. ¿Qué significa el estado de la nieve?
Las salidas de continuidad y ROS son indicadores modelados. Una observación sectorial de un parte no equivale a una medición individual por pista. [EVIDENCIA] backend/app/engine.py; backend/app/snow_observations.py.

## 7. ¿Existe calibración independiente?
No consta calibración pista a pista ni backtest externo con observaciones independientes, partición temporal y métricas acordadas. [HUECO] Datos de campo y protocolo de validación.

## 8. ¿Qué significa P10–P90?
Dispersión del ensemble. No se ha calibrado como intervalo predictivo. [EVIDENCIA] frontend/app.js; docs/LEGAL_DISCLAIMER.md.

## 9. ¿Qué aporta la trazabilidad?
Identidad SHA-256 canónica del contenido del snapshot y un identificador separado por captura. Permite distinguir contenido y evento de captura; no demuestra que la fuente sea exacta. [EVIDENCIA] backend/app/db.py; backend/tests/test_weather_snapshot_persistence.py.

## 10. ¿Las geometrías son oficiales?
No. El catálogo y las geometrías OSM no equivalen a límites oficiales ni a trazados certificados por la estación. [EVIDENCIA] data/README.md; docs/COMMERCIAL_MVP_0.6.1.md.

## 11. ¿Se han procesado DEM y Sentinel reales de la estación?
No consta un conjunto real de DEM, Sentinel-1/2 o tracks GNSS de Formigal/Panticosa procesado y validado en esta revisión. Los formularios geoespaciales aceptan ficheros compatibles, pero no acreditan datos reales. [EVIDENCIA] backend/app/geospatial_pipeline.py; docs/COMMERCIAL_MVP_0.6.1.md.

## 12. ¿Puede utilizarse para abrir o cerrar pistas?
No. No debe intervenir en decisiones de explotación, seguridad, rescate, apertura/cierre ni gestión de remontes. [EVIDENCIA] docs/LEGAL_DISCLAIMER.md; docs/PILOT_AGREEMENT_DRAFT.md.

## 13. ¿Está desplegado?
Railway informa el deployment actual como SUCCESS y los servicios NIEVE y Postgres como ONLINE. La lectura HTTP posterior al despliegue no se completó mediante el transporte disponible; no se presenta la salud funcional de endpoints como verificada. [EVIDENCIA] docs/agent/STATE.yaml; CI run #1088.

## 14. ¿Qué demuestra /ready?
La disponibilidad técnica de conexión, PostGIS y esquema en el instante de la consulta. No demuestra calidad de datos ni validez científica. [EVIDENCIA] backend/app/db.py; backend/app/main.py.

## 15. ¿El valor runtime de PERSISTENCE_AUTO_INIT está confirmado?
No. El default del código es false, pero no se ha leído el valor efectivo del proceso Railway. [EVIDENCIA] backend/app/db.py; docs/agent/STATE.yaml.

## 16. ¿Qué se guarda en PostgreSQL?
El esquema registra pistas, predicciones, ejecuciones, snapshots meteorológicos, capturas y observaciones normalizadas. Las alertas se proyectan en memoria; no hay tablas persistidas alert/alert_event en el esquema auditado. [EVIDENCIA] docs/agent/RC1-F1-RECONCILIATION.md.

## 17. ¿Qué licencias se aplican a los mapas y satélite?
OpenStreetMap está bajo ODbL y requiere atribución. Los datos Sentinel de Copernicus tienen acceso abierto según su aviso legal; otros materiales del portal y las teselas pueden tener condiciones distintas. [EVIDENCIA] https://www.openstreetmap.org/copyright; https://cds.climate.copernicus.eu/licences/ec-sentinel; https://dataspace.copernicus.eu/terms-and-conditions.

## 18. ¿Qué datos debe aportar la estación?
Geometrías autorizadas, observaciones fechadas con unidades y método, fuente meteorológica con derechos de uso comercial y un responsable técnico. Para evaluar desempeño científico hacen falta observaciones independientes comparables. [EVIDENCIA] docs/ONE_PAGER_STATION_PILOT.md; docs/PILOT_AGREEMENT_DRAFT.md.

## 19. ¿Cómo se fija el precio?
No existe tarifa aprobada en el repositorio. Se emite presupuesto individual según alcance geográfico, datos, integraciones, duración, soporte y entregables. [EVIDENCIA] docs/COMMERCIAL_MVP_0.6.1.md.

## 20. ¿El acuerdo está listo para firma?
No. El acuerdo y el aviso legal son borradores que requieren cumplimentación y revisión jurídica. [EVIDENCIA] docs/PILOT_AGREEMENT_DRAFT.md; docs/LEGAL_DISCLAIMER.md.
