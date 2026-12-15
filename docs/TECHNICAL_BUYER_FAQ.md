# FAQ técnico para comprador — NIEVE

Cada respuesta separa la evidencia disponible del hueco no verificado.

## 1. ¿Qué es NIEVE?

Una plataforma en modo sombra con herramientas ejecutivas P0 para Formigal y un panel P1 de consulta de fuentes públicas cuya cobertura puede incluir Formigal, Panticosa y la cuenca del Gállego según cada proveedor. P1 no crea predicciones por pista en esos ámbitos. [EVIDENCIA] `backend/app/main.py`; `frontend/index.html`; `docs/COMMERCIAL_MVP_0.6.1.md`.

## 2. ¿Se utiliza para decidir apertura o cierre?

No. No produce una decisión operativa ni está validado para autorizar aperturas. [EVIDENCIA] `docs/LEGAL_DISCLAIMER.md`; `docs/ONE_PAGER_STATION_PILOT.md`.

## 3. ¿Qué previsión meteorológica utiliza?

El runtime actual está en DATA_MODE=demo y commercial_forecast_configured=false, verificado por CI main #1559. Open-Meteo comercial solo puede activarse con plan, clave y endpoint customer-api.open-meteo.com; el endpoint gratuito se rechaza para servicios de pago. Es previsión, no observación de estación. [EVIDENCIA] https://open-meteo.com/en/pricing; https://open-meteo.com/en/terms; `backend/app/weather.py`.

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

El motor/modelado P0 está limitado a Formigal. El panel P1 consulta fuentes cuya cobertura puede incluir Formigal, Panticosa y cuenca del Gállego, según el proveedor. No equivale a predicción por pista para todas esas zonas. [EVIDENCIA] `frontend/index.html`; `backend/app/catalog.py`; `docs/COMMERCIAL_MVP_0.6.1.md`.

## 10. ¿Incluye mapa geográfico o cartografía offline?

Incluye consulta WCS del MDT05 CNIG y derivados de pendiente, orientación y bandas de elevación sobre terreno desnudo. No incluye geometría GPS oficial de cada pista ni un gemelo GIS certificado de Aramón; OpenSnowMap es comunitario. [EVIDENCIA] `backend/app/public_dem.py`; `docs/COMMERCIAL_MVP_0.6.1.md`.

## 11. ¿Qué significa `ready`?

Significa que la sonda técnica encontró PostGIS y las tablas requeridas en el momento de la consulta. No significa que los datos sean completos, que el modelo esté validado ni que sea apto para uso operativo. [EVIDENCIA] `backend/app/db.py`; `backend/app/main.py`.

## 12. ¿Qué ocurre si la persistencia no está disponible?

`/ready` devuelve 503 y las rutas de predicción rechazan la petición antes de ejecutar la simulación cuando falta el esquema. [EVIDENCIA] `backend/app/main.py`; `backend/tests/test_persistence_readiness_integration.py`.

## 13. ¿Puede utilizarse para seguridad, aludes o apertura?

No. No estima peligro de aludes ni estabilidad del manto y no debe utilizarse para decisiones de apertura/cierre, transitabilidad o seguridad. [EVIDENCIA] `docs/LEGAL_DISCLAIMER.md`; `docs/PILOT_AGREEMENT_DRAFT.md`.

## 14. ¿Qué puede contratarse?

Un piloto técnico de evaluación de datos públicos y procedencia de 4–8 semanas, en modo sombra, ofrecido por presupuesto individual tras delimitar alcance. No hay tarifa aprobada en el repositorio. El acuerdo requiere completar partes, precio, impuestos, responsabilidades y revisión jurídica antes de firma o cobro. [EVIDENCIA] `docs/COMMERCIAL_MVP_0.6.1.md`; `docs/PILOT_AGREEMENT_DRAFT.md`.
