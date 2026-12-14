# FAQ técnico para comprador — NIEVE

Cada respuesta separa la evidencia disponible del hueco no verificado.

## 1. ¿Qué es NIEVE?

Un MVP experimental para explorar escenarios meteorológicos y nivológicos simplificados en Formigal, con trazabilidad de fuentes y capturas. [EVIDENCIA] `backend/app/main.py`; `frontend/index.html`; `docs/COMMERCIAL_MVP_0.6.1.md`.

## 2. ¿Se utiliza para decidir apertura o cierre?

No. No produce una decisión operativa ni está validado para autorizar aperturas. [EVIDENCIA] `docs/LEGAL_DISCLAIMER.md`; `docs/ONE_PAGER_STATION_PILOT.md`.

## 3. ¿Qué previsión meteorológica utiliza?

Open-Meteo comercial solo con clave de plan y endpoint `customer-api.open-meteo.com`. El endpoint gratuito se rechaza; sin clave, el backend usa demostración sintética. Es previsión, no observación de estación. La atribución CC BY 4.0 se muestra junto a la fuente. [EVIDENCIA] https://open-meteo.com/en/pricing; https://open-meteo.com/en/terms. [EVIDENCIA] `backend/app/weather.py`; `backend/tests/test_data_sources.py`; `frontend/app.js`.

## 4. ¿Tiene mediciones de nieve por pista?

No consta una serie independiente validada pista a pista. Puede mostrar observaciones sectoriales del parte público de Aramón cuando son utilizables. [EVIDENCIA] `backend/app/snow_observations.py`. [HUECO] No hay medición de campo individual por pista.

## 5. ¿Qué horizontes presenta?

24 h, 48 h, 72 h, 7 días y 14 días. Son horizontes discretos, no una serie horaria por pista. [EVIDENCIA] `backend/app/engine.py`; `frontend/app.js`.

## 6. ¿Cómo se identifica una captura meteorológica?

El contenido canónico tiene SHA-256 y cada captura dispone de un `capture_id`; la hora de captura se distingue de la hora de referencia del pronóstico. [EVIDENCIA] `backend/app/db.py`; `backend/tests/test_weather_snapshot_persistence.py`.

## 7. ¿Los cuantiles P10–P90 son intervalos calibrados?

No. Representan dispersión del ensemble y no se han calibrado como intervalos predictivos. [EVIDENCIA] `frontend/app.js`; `docs/LEGAL_DISCLAIMER.md`.

## 8. ¿Existe validación científica independiente?

No consta un backtest externo con observaciones independientes, partición temporal y métricas acordadas. [HUECO] La validación científica y de campo sigue pendiente.

## 9. ¿Qué ámbito cubre el MVP?

Formigal. Panticosa no está incluida porque faltan cotas individuales verificadas y una configuración meteorológica admitida para ese ámbito. [EVIDENCIA] `frontend/index.html`; `frontend/coverage.js`; `backend/app/catalog.py`.

## 10. ¿Incluye mapa geográfico o cartografía offline?

No. La vista disponible es un esquema por sectores y no representa posiciones geográficas. [EVIDENCIA] `frontend/index.html`; `frontend/app.js`.

## 11. ¿Qué significa `ready`?

Significa que la sonda técnica encontró PostGIS y las tablas requeridas en el momento de la consulta. No significa que los datos sean completos, que el modelo esté validado ni que sea apto para uso operativo. [EVIDENCIA] `backend/app/db.py`; `backend/app/main.py`.

## 12. ¿Qué ocurre si la persistencia no está disponible?

`/ready` devuelve 503 y las rutas de predicción rechazan la petición antes de ejecutar la simulación cuando falta el esquema. [EVIDENCIA] `backend/app/main.py`; `backend/tests/test_persistence_readiness_integration.py`.

## 13. ¿Puede utilizarse para seguridad, aludes o apertura?

No. No estima peligro de aludes ni estabilidad del manto y no debe utilizarse para decisiones de apertura/cierre, transitabilidad o seguridad. [EVIDENCIA] `docs/LEGAL_DISCLAIMER.md`; `docs/PILOT_AGREEMENT_DRAFT.md`.

## 14. ¿Qué puede contratarse?

Un piloto técnico de evaluación de 4–8 semanas, en modo sombra, sujeto a revisión jurídica, acuerdo específico, licencia de datos y designación de responsables. Precio, impuestos y entidad contratante no están fijados en el repositorio. [EVIDENCIA] `docs/COMMERCIAL_MVP_0.6.1.md`; `docs/PILOT_AGREEMENT_DRAFT.md`.
