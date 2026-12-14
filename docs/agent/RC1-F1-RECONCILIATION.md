# RC1 F1 — reconciliación de inventario, alertas y persistencia

Fecha de auditoría: 14 diciembre 2026. Base de trabajo: main `31de15e0a238146341da359701b78c1def15b0e6`.

## Inventario

- [VERIFICADO] El catálogo actual contiene 147 entradas: 101 de Formigal y 46 de Panticosa. La suma coincide con el total.
- [VERIFICADO] Las 101 entradas de Formigal se corroboran también en la prueba de contrato del endpoint de pistas.
- [AUSENTE / NO VERIFICADO] El valor 222 no tiene una definición demostrable en el catálogo, en el contrato de `GET /api/alerts` ni en la evidencia recuperada del lock. No se asigna a alertas, pistas, eventos ni evaluaciones.

## Contrato de alertas

- [VERIFICADO] `GET /api/alerts` calcula `items` y `evaluations` en memoria mediante `_build_alert_contract`.
- [VERIFICADO] `total_alert_records` es `len(items)`; `affected_pistes` es el número de `piste_id` distintos dentro de `items`.
- [VERIFICADO] El endpoint persiste predicciones antes de responder, pero no inserta alertas en una tabla propia.
- [VERIFICADO] El esquema actual contiene `forecast_run`, `piste_prediction` y `weather_snapshot_capture`; no define tablas `alert` ni `alert_event`.
- [VERIFICADO] `weather_snapshot_capture` registra capturas meteorológicas; no debe denominarse evento de alerta. `forecast_run` es un registro de ejecución, no una tabla genérica de eventos.
- [MODELADO] Por pista y pasada completa hay 5 horizontes y 2 evaluaciones por horizonte (10 evaluaciones estructurales por pista). No equivalen a alertas emitidas.

## Fixture reproducible Compose/PostGIS

La PR #52 incorpora un test determinista en la base PostGIS local levantada por `scripts/demo.sh`. Inserta dos pistas ficticias, un forecast run, diez filas de predicción, un snapshot y una captura. Construye alertas en memoria para las mismas dos pistas. Todo ocurre en una única transacción que se revierte al finalizar.

**[VERIFICADO]** CI exacto #1078 (run ID `49295059593`), HEAD `b05ca0eddbd41eec960530397a012785786e9468`: 7/7 jobs SUCCESS. El paso Compose/PostGIS publicó:
- 20 alert records calculados en memoria;
- 2 piste IDs distintos entre esos alert records;
- 20 evaluaciones;
- 2 filas de catálogo de fixture;
- 10 filas de predicción para 2 piste IDs;
- 1 registro `forecast_run`;
- 1 registro `weather_snapshot_capture`;
- `alert` y `alert_event` ausentes (`to_regclass` devolvió NULL para ambas).

Son recuentos del fixture sintético de dos pistas, no cifras reales del catálogo ni evidencia de que 222 represente alguno de ellos. En el mismo run, browser E2E terminó con 77 passed y 22 skipped; matriz Chromium/Firefox/WebKit × móvil/tablet/escritorio; Lighthouse, upload de artefactos y limpieza Compose SUCCESS. La suite general, PostgreSQL, PostGIS, governance, commercial-package y W42 también SUCCESS.

## Inicialización e incidente

- [VERIFICADO] En main `31de15e0a238146341da359701b78c1def15b0e6`, `backend/app/db.py` usa `PERSISTENCE_AUTO_INIT=false` por defecto. Docker Compose también fija `false`.
- [AUSENTE / NO VERIFICADO] El valor efectivo de `PERSISTENCE_AUTO_INIT` en el runtime actual de Railway no se ha podido leer. No se infiere desde el default del código.
- [VERIFICADO] Los eventos lazy-init descritos en INCIDENT-001 pertenecen a la ventana histórica del 13 de diciembre. No demuestran el valor actual.
- [AUSENTE / NO VERIFICADO] El contenido e integridad de las filas históricas de producción no se han consultado. No se ejecutó SQL ni se escribieron datos en producción.

## Bloqueos de F1 fuera del fixture

- [AUSENTE / NO VERIFICADO] No existe correspondencia documentada para 222.
- [AUSENTE / NO VERIFICADO] No se ha guardado un payload meteorológico real. La misión requiere verificar licencia, atribución y redistribución antes de conservarlo.
- [AUSENTE / NO VERIFICADO] El checkpoint de la misión deja pendiente la aceptación humana de los términos de MET Norway o una fuente comercial alternativa. No se aceptaron términos ni se creó cuenta durante esta ejecución.
- [VERIFICADO] La PR #52 superó CI exacto #1078 en su HEAD `b05ca0eddbd41eec960530397a012785786e9468`; cualquier cambio posterior exige nueva ejecución exact-head. La PR sigue sin fusionar. La prueba de fixture no cierra por sí sola los bloqueos legales ni acredita datos meteorológicos reales.

## Límites

No se modificaron módulos científicos protegidos, catálogo, umbrales, SHA-256 canónico, Railway ni producción. No se ejecutaron endpoints de predicción/alertas en producción.
