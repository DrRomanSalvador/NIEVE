# FAQ técnico para comprador — NIEVE

Cada respuesta separa la evidencia disponible del hueco no verificado.

## 1. ¿Qué es NivoFusion-Pyrenees?
Prototipo experimental de exploración de escenarios meteorológicos y nivológicos simplificados para Formigal y Panticosa. [EVIDENCIA] backend/app/main.py; frontend/index.html; docs/SALES_DECK_8_SLIDES.md.

## 2. ¿Se utiliza para decidir apertura o cierre de pistas?
No. No produce una decisión operativa ni está validado para autorizar aperturas. [EVIDENCIA] docs/LEGAL_DISCLAIMER.md; docs/ONE_PAGER_STATION_PILOT.md.

## 3. ¿Qué previsión meteorológica utiliza?
La integración disponible consulta Open-Meteo y mantiene un modo de demostración sintética. [EVIDENCIA] backend/app/weather.py; backend/app/main.py.

## 4. ¿Tiene mediciones de nieve por pista?
No consta una serie independiente validada pista a pista. Puede mostrar observaciones sectoriales del parte público de Aramón cuando son utilizables. [EVIDENCIA] backend/app/snow_observations.py. [HUECO] No hay medición de campo individual por pista.

## 5. ¿Qué horizontes presenta?
24 h, 48 h, 72 h, 7 días y 14 días. Son cinco horizontes discretos. [EVIDENCIA] backend/app/engine.py; frontend/app.js.

## 6. ¿Cómo se identifica una captura meteorológica?
El contenido canónico tiene SHA-256 y cada captura dispone de un capture_id; la hora de captura se distingue de la hora de referencia del pronóstico. [EVIDENCIA] backend/app/db.py; backend/tests/test_weather_snapshot_persistence.py.

## 7. ¿Los cuantiles P10–P90 son intervalos calibrados?
No. Representan dispersión del ensemble y no se han calibrado como intervalos predictivos. [EVIDENCIA] frontend/app.js; docs/LEGAL_DISCLAIMER.md.

## 8. ¿Existe validación científica independiente del modelo?
No consta un backtest externo con observaciones independientes, partición temporal y métricas acordadas. [HUECO] La validación científica y de campo sigue pendiente.

## 9. ¿Está disponible la persistencia en producción?
El GET de /api/health consultado el 13-12-2026 a las 18:59 UTC devolvió persistence.state=ready, PostGIS 3.7.0 y auto_init=true. [EVIDENCIA] Salida del job Railway read-only del CI run #460.

## 10. ¿La inicialización de producción se hizo con la migración versionada?
No. Los logs de Railway registran persistence_auto_init_executed durante peticiones HTTP. No se observó una ejecución del workflow production-migrate en las últimas 30 ejecuciones de Actions consultadas. [EVIDENCIA] logs de producción del 13-12-2026; historial de Actions. [HUECO] La verificación de esquema versionado en producción sigue pendiente.

## 11. ¿Qué significa ready?
Significa que la sonda técnica encontró PostGIS y las tablas requeridas en el momento de la consulta. No significa que los datos sean completos, que el modelo esté validado ni que sea apto para uso operativo. [EVIDENCIA] backend/app/db.py; backend/app/main.py.

## 12. ¿Qué ocurre si la persistencia no está disponible?
/ready devuelve 503 y las rutas de predicción rechazan la petición antes de ejecutar la simulación cuando falta el esquema. [EVIDENCIA] backend/app/main.py; backend/tests/test_persistence_readiness_integration.py.

## 13. ¿La aplicación puede escribir en base de datos durante una petición?
Sí. Las capturas meteorológicas, predicciones y observaciones normalizadas se persisten durante el flujo de petición. Con PERSISTENCE_AUTO_INIT=true, la inicialización puede ejecutar DDL y siembras. [EVIDENCIA] backend/app/db.py; logs de Railway. [LÍMITE] No se debe confundir persistencia funcional con migración versionada.

## 14. ¿Hay geometría GPS verificada para cada pista?
No. El visor solo dibuja geometrías que superan las comprobaciones de procedencia y validez. [EVIDENCIA] backend/app/db.py; frontend/app.js. [HUECO] Cobertura completa de geometrías verificadas.

## 15. ¿Integra DEM o satélite Sentinel?
No hay integración de DEM/Sentinel descargada, procesada y validada para el piloto. [HUECO] Fase 5 permanece pendiente de AOI confirmado, acceso y comprobaciones de cobertura/licencia.

## 16. ¿Qué API ofrece?
API HTTP basada en FastAPI, con rutas de salud, readiness, catálogo, predicciones, alertas y estado de observaciones/geoespacial. [EVIDENCIA] backend/app/main.py.

## 17. ¿Qué se mide en un piloto?
Cobertura, completitud, emparejamiento temporal, acuerdo, sesgo y error absoluto cuando las fuentes miden la misma magnitud y unidad. [MODELADO] El protocolo y los umbrales deben acordarse antes de analizar datos. [HUECO] No existen métricas de rendimiento real del modelo aprobadas.

## 18. ¿Puede conectarse a apertura/cierre o remontes?
No forma parte del alcance actual. No existe automatización operativa autorizada. [EVIDENCIA] docs/LEGAL_DISCLAIMER.md; docs/PILOT_AGREEMENT_DRAFT.md.

## 19. ¿Qué controles de seguridad y licencias están cerrados?
No se debe afirmar que el paquete completo de secret scan, auditoría de dependencias, SBOM, inventario de licencias y revisión adversarial esté cerrado. [HUECO] La gobernanza automatizada C6 está pendiente de evidencia final.

## 20. ¿Qué necesita la estación para empezar?
Responsable técnico, geometrías autorizadas, observaciones fechadas con unidades y método, registros operativos pertinentes y revisión de licencias. [EVIDENCIA] docs/ONE_PAGER_STATION_PILOT.md; docs/PILOT_AGREEMENT_DRAFT.md.
