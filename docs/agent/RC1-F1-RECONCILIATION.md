# RC1 F1 — reconciliación de inventario, alertas y persistencia

Fecha de auditoría: 14 diciembre 2026.
Base de trabajo antes de la integración: `31de15e0a238146341da359701b78c1def15b0e6`.
Integración F1 en main: PR #53, merge `bcc7aff3966ca126fb22c80926728df422fa5453`. Corrección de trazabilidad: PR #54, merge `4e182e366b4552f380c9cb565f22829bf5b417de`.

## Inventario

- [VERIFICADO] El catálogo auditado contiene 147 entradas: 101 de Formigal y 46 de Panticosa. La suma coincide con el total.
- [VERIFICADO] Las 101 entradas de Formigal se corroboran también en la prueba de contrato del endpoint de pistas.
- [AUSENTE / NO VERIFICADO] El valor 222 no tiene una definición demostrable en el catálogo, en el contrato de `GET /api/alerts` ni en la evidencia recuperada del lock. No se asigna a alertas, pistas, eventos ni evaluaciones.

## Contrato de alertas

- [VERIFICADO] `GET /api/alerts` calcula `items` y `evaluations` en memoria mediante `_build_alert_contract`.
- [VERIFICADO] `total_alert_records` es `len(items)`; `affected_pistes` es el número de `piste_id` distintos dentro de `items`.
- [VERIFICADO] El endpoint persiste predicciones antes de responder, pero no inserta alertas en una tabla propia.
- [VERIFICADO] El esquema auditado contiene `forecast_run`, `piste_prediction` y `weather_snapshot_capture`; no define tablas `alert` ni `alert_event`.
- [VERIFICADO] `weather_snapshot_capture` registra capturas meteorológicas; no debe denominarse evento de alerta. `forecast_run` es un registro de ejecución, no una tabla genérica de eventos.
- [MODELADO] Por pista y pasada completa hay 5 horizontes y 2 evaluaciones por horizonte (10 evaluaciones estructurales por pista). No equivalen a alertas emitidas.

## Fixture reproducible Compose/PostGIS

La PR #53 incorpora un test determinista en la base PostGIS local levantada por `scripts/demo.sh`. Inserta dos pistas ficticias, un forecast run, diez filas de predicción, un snapshot y una captura. Construye alertas en memoria para las mismas dos pistas. Todo ocurre en una única transacción que se revierte al finalizar.

**[VERIFICADO]** CI exacto de PR #53: run #1081 (ID `49295900379`), HEAD `1d42bcc5ed62523f6e1680f0e4d3364dfb81ec0c`; 7/7 jobs SUCCESS. El paso Compose/PostGIS pasó y el log del job `browser-e2e` confirma la ejecución de la prueba de reconciliación.

El fixture comprueba y publica estos recuentos:
- 20 alert records calculados en memoria;
- 2 `piste_id` distintos entre esos alert records;
- 20 evaluaciones;
- 2 filas de catálogo de fixture;
- 10 filas de predicción para 2 `piste_id`;
- 1 registro `forecast_run`;
- 1 registro `weather_snapshot_capture`;
- tablas `alert` y `alert_event` ausentes (`to_regclass` devuelve NULL para ambas).

Son recuentos del fixture sintético de dos pistas, no cifras reales del catálogo ni evidencia de que 222 represente alguno de ellos. En el mismo run #1081, browser E2E terminó con 77 passed y 22 skipped; matriz Chromium/Firefox/WebKit × móvil/tablet/escritorio; Lighthouse, upload de artefactos y limpieza Compose SUCCESS. La suite general, PostgreSQL, PostGIS, governance, commercial-package y W42 también SUCCESS.

## Inicialización e incidente

- [VERIFICADO] En la base de trabajo pre-merge `31de15e0a238146341da359701b78c1def15b0e6`, `backend/app/db.py` usa `PERSISTENCE_AUTO_INIT=false` por defecto. Docker Compose también fija `false`.
- [AUSENTE / NO VERIFICADO] El valor efectivo de `PERSISTENCE_AUTO_INIT` en el runtime actual de Railway no se ha podido leer. No se infiere desde el default del código.
- [VERIFICADO] Los eventos lazy-init descritos en INCIDENT-001 pertenecen a la ventana histórica del 13 de diciembre. No demuestran el valor actual.
- [AUSENTE / NO VERIFICADO] El contenido e integridad de las filas históricas de producción no se han consultado. No se ejecutó SQL ni se escribieron datos en producción.

## Fuentes meteorológicas alternativas revisadas — 14 diciembre 2026

La revisión de condiciones públicas identifica dos candidatos; ninguno se ha activado ni se ha usado para fabricar un payload de prueba.

- **NOAA GFS / AWS Open Data** — [VERIFICADO] El registro de AWS Open Data describe los datos NOAA GFS como abiertos al público y utilizables, solicita atribución y prohíbe sugerir respaldo institucional de NOAA. El bucket público indica acceso sin cuenta AWS y cuatro ciclos diarios (cada seis horas). La misma ficha contiene referencias de resolución de 28 km y 13 km para contextos distintos; la resolución efectiva del archivo elegido debe verificarse en sus metadatos GRIB antes de cualquier uso. No se descargó ni validó un archivo, no se verificó estabilidad de acceso en tres sondeos y no existe adaptador NIEVE probado. Fuente: https://registry.opendata.aws/noaa-gfs-bdp-pds/
- **AEMET OpenData** — [VERIFICADO] La nota legal de AEMET permite reutilización comercial y no comercial con atribución, sin desnaturalizar el sentido de los datos ni sugerir respaldo de AEMET. El catálogo API expone operaciones de predicción de montaña y predicción nivológica; la documentación indica que el acceso API requiere una API key. No se ha solicitado ni configurado una clave. Fuentes: https://www.aemet.es/es/nota_legal ; https://opendata.aemet.es/dist/ ; https://opendata.aemet.es/centrodedescargas/info
- **MET Norway** — [AUSENTE / NO VERIFICADO] No se aceptaron términos ni se creó una cuenta durante esta ejecución.

**Conclusión de admisión:** NOAA GFS y AEMET son candidatos documentados, no fuentes activas. La licencia pública de estos candidatos reduce la dependencia de aceptar MET Norway, pero no sustituye B2 (acceso estable y esquema validado), B3 (valor OOS o cobertura única) ni la verificación de atribución en el producto. AEMET requiere una API key del propietario. No se ha guardado ningún payload meteorológico real.

## Bloqueos de F1 fuera del fixture

- [AUSENTE / NO VERIFICADO] No existe correspondencia documentada para 222.
- [AUSENTE / NO VERIFICADO] No se ha guardado un payload meteorológico real. Hay candidatos con condiciones públicas favorables, pero ninguno ha superado sondeos técnicos, validación de esquema ni puerta B3; no se copia un archivo sin completar esa comprobación.
- [VERIFICADO] PR #53 fue fusionada en main mediante `bcc7aff3966ca126fb22c80926728df422fa5453`; PR #54 corrigió su trazabilidad y fue fusionada mediante `4e182e366b4552f380c9cb565f22829bf5b417de`. CI exact-head #1081 y #1083, respectivamente, terminaron 7/7 SUCCESS. CI main #1084 sobre `4e182e3` también terminó 7/7 SUCCESS.
- [VERIFICADO] El merge #54 disparó el despliegue automático Railway `f6d88e22-39e5-4bce-bff3-934e1ba451b8`, SUCCESS. NIEVE y Postgres quedaron ONLINE 1/1, sin warnings, criticals ni fallos recientes. No se ejecutó un comando manual de despliegue ni se modificó configuración Railway; el patch staged previo sigue sin aplicar.
- [AUSENTE / NO VERIFICADO] El valor efectivo de PERSISTENCE_AUTO_INIT en Railway no se ha podido leer. El default del código en main es false; no se extrapola al runtime.
- [AUSENTE / NO VERIFICADO] INCIDENT-001 permanece abierto: no se inspeccionó el contenido ni la integridad de las filas históricas de producción. No se ejecutó SQL ni se escribieron datos en producción.

## Estado posterior a PR #55 — 14 diciembre 2026

- [VERIFICADO] PR #55 fusionada en `ff1861b37f708ace2fcc73d10a35383b024faca4`; su CI exact-head #1085/run `49298698804` terminó 7/7 SUCCESS. La PR reconcilió `STATE.yaml` y este informe.
- [VERIFICADO] CI post-merge #1086/run `49299469639` sobre `ff1861b...` terminó 7/7 SUCCESS: test, Postgres, PostGIS, browser-e2e, governance, W42 y paquete comercial. Browser E2E, Lighthouse, upload de artefactos y cleanup Compose SUCCESS. Artefacto browser-e2e: `16759480842`.
- [VERIFICADO] El merge #55 disparó automáticamente el despliegue Railway `bfb0a49b-95e7-44c6-b455-21309ceaeecd`, SUCCESS, región SFO, commit `ff1861b...`. Esto contradice el no-deploy lock de Issue #25. No se emitió un despliegue manual ni se modificó configuración Railway. No se ejecutó rollback.
- [AUSENTE / NO VERIFICADO] La resolución de Railway no permitió obtener detalle de réplicas, variables runtime ni dominios; el runtime `PERSISTENCE_AUTO_INIT` continúa sin verificar. No se pudieron completar GET permitidos de salud tras el despliegue.
- [VERIFICADO] El staged patch `a7d5d092-cf0f-4fcc-80a8-898f4bc18daa` continúa pendiente con dos cambios de Postgres; no se aplicó.

**Estado:** F1 técnico/documental integrado en main y CI post-merge 7/7 verde. No equivale al cierre global de RC1 ni a un MVP vendible.

## Límites

No se modificaron módulos científicos protegidos, catálogo, umbrales ni SHA-256 canónico. No se modificó configuración Railway. Los merges de PR #53 y #54 activaron despliegues automáticos por la integración existente de main. No se ejecutaron endpoints de predicción/alertas ni consultas SQL en producción.
