# Release checkpoint — 15 diciembre 2026

## Estado verificado

- PR #82 (`feat(p1): derive slope aspect and elevation bands from official MDT05`) está fusionada. Merge/deployment commit: `2484f1b4b5e7d8defc414631e15e54979c30a608`.
- PR #82 CI run `49566259564`: 7/7 jobs SUCCESS (test, browser-e2e, PostGIS schema integration, governance, W42 audit, PostgreSQL integration, commercial package).
- Push CI a main para ese SHA: run `49567357423`, #1550. En el último chequeo: w42-audit SUCCESS; PostgreSQL, tests, PostGIS, browser-e2e y governance IN_PROGRESS; ECMWF live probe SKIPPED. No atribuir éxito global hasta que finalice.
- Railway deployment `32bbf507-f2fd-4bb4-abcb-1147ad1350fd`: SUCCESS, SFO, commit metadata `2484f1b4b5e7d8defc414631e15e54979c30a608`.
- Logs del deployment confirman arranque y HTTP 200 en `/api/health`, `/ready` y `/api/metadata`; el host observado en los registros HTTP es `nieve-production.up.railway.app`.
- Railway environment status: NIEVE y Postgres online, 1/1 réplicas, 0 warnings, 0 criticals, 0 fallos recientes.
- El valor de `DATA_MODE`, `OPEN_METEO_API_KEY`, `OPEN_METEO_BASE_URL` y `PERSISTENCE_AUTO_INIT` no ha sido leído en esta revisión. La API conectada expone nombres de variables compartidas, no valores.

## Correcciones de documentación realizadas en esta rama

- El README anterior mantenía un estado del 14 de diciembre, un historial del 13 de diciembre y una sección de capacidades que ya no correspondían a la cabeza actual.
- También decía que no había DEM integrado, aunque PR #82 ya añade derivados de terreno desde CNIG MDT05. La nueva redacción distingue el adaptador de terreno de cualquier observación de nieve o GIS oficial de pistas.
- El nuevo README identifica ECMWF como adaptador integrado pero desactivado; no confunde integración de código con activación comercial.
- Se separa la evidencia de CI de PR de la CI de push a main, que seguía ejecutándose al registrar este checkpoint.
- Se documentan el smoke HTTP de Railway y la diferencia entre SHA del deployment y SHA servido en el cuerpo de la aplicación.

## Restricciones externas que no se pueden resolver editando README o issues

1. Clave/plan comercial de Open-Meteo y verificación de sus variables efectivas, si se quiere usar ese proveedor comercial.
2. Revisión jurídica y cumplimentación del acuerdo, precio, impuestos, alcance, soporte y responsabilidades del piloto.
3. Datos de campo/GIS del propietario con autorización y derechos documentados.
4. Observaciones independientes y protocolo preregistrado para calibración y backtest OOS.
5. Activación ECMWF: tres ciclos de ejecución distintos, prueba técnica estable y evaluación de valor; un ciclo repetido no satisface la puerta.
6. Autenticación, roles, sincronización multiusuario y persistencia de decisiones del lado servidor si el piloto requiere colaboración multiusuario.

Estas dependencias no se deben eliminar de la documentación ni marcar como completadas sin evidencia.

## Pendiente operativo

- CI de push a main run `49567357423` debe finalizar y revisarse.
- Capturar respuesta que identifique el SHA de build servido, no solo el SHA metadata del deployment.
- Confirmar configuración efectiva de variables mediante una vía autorizada que permita leerla; no exponer secretos.
- Revisar el patch Railway staged `a7d5d092-cf0f-4fcc-80a8-898f4bc18daa` (dos cambios en Postgres, incluyendo `DATABASE_PUBLIC_URL`) antes de aplicarlo. No aplicarlo sin conocer su diff e impacto.
- Mantener issue #78 abierto hasta cerrar capas, contratos y validación según su Definition of Done. Issue #25 es el mandato global y debe reflejar el checkpoint más reciente.

## Clasificación del producto

**MVP comercializable como piloto técnico en modo sombra**, sujeto a completar condiciones contractuales y dependencias de datos/licencia. **No es un predictor nivológico validado ni un sistema de decisión operativa.**
