# NIEVE MVP acceptance

Actualización: 24 de diciembre de 2026.

## Implementado y validado en CI

- [x] Contratos de datos, estados de procedencia y fail-closed ante datos ausentes o caducados.
- [x] Dashboard con KPIs, filtros, detalle por pista y estados de carga/error.
- [x] Persistencia PostgreSQL de snapshots meteorológicos y sus capturas.
- [x] Historial persistido por estación, rango UTC, paginación y separación Formigal/Panticosa.
- [x] Vínculo inmutable entre cada ejecución de predicción y el SHA-256 del snapshot meteorológico usado; las ejecuciones antiguas sin vínculo se muestran sin procedencia, no se reconstruye.
- [x] Exportación CSV UTF-8 y PDF con límites de filas y advertencias explícitas sobre el carácter modelado de los resultados.
- [x] API de planificación con validación estricta, discriminación obligatoria por estación y clave compartida de 32+ caracteres.
- [x] Estado operativo explícito: no se infiere que una pista esté abierta cuando falta el dato.
- [x] Los espesores del parte Aramón se conservan como contexto sectorial; nunca se usan como condición inicial de una pista individual. El motor rechaza observaciones sin alcance y pista exactos.
- [x] Cotas y longitudes proxy no verificadas no se usan como covariables numéricas; sin datos específicos, el alcance se declara como celda meteorológica compartida del resort.
- [x] Contexto turístico IAEST separado de observaciones de estación y demanda diaria.
- [x] Contexto editorial Nevasport expuesto como referencia, sin promoverlo a dato observado.
- [x] Endpoint bajo demanda para Formigal Weather con validación de coordenadas, timestamps, frescura por modelo y rangos físicos; falla cerrado si el feed no es válido.
- [x] El campo AEMET «espesor de nieve acumulado» se interpreta como espesor total del manto en el punto nivométrico (Formigal Sarrios / Panticosa Petrosos), nunca como nieve nueva de 24 h; se aplica caducidad de 36 h y se conserva la fecha de observación. Nieve reciente 24 h queda no disponible si el boletín no la publica explícitamente.
- [x] Panel separado de avisos meteorológicos oficiales AEMET CAP: severidad, urgencia, certeza, validez, ámbito, instrucciones, fuente y estado desconocido ante fallo; consulta de interfaz cada 60 s y caché de servidor de 120 s.
- [x] Panel separado del boletín regional de aludes CAAML de Aragón: niveles categóricos, validez y referencias originales de altitud/orientación; sin proyección a pista ni conversión a índice lineal.
- [x] Bloqueo de reutilización del boletín de Aragón en modo comercial si no existe autorización previa y expresa por escrito; la interfaz enlaza solo a la página de inicio oficial.
- [x] Las alertas del modelo permanecen separadas de los avisos oficiales; ausencia de feed, datos no utilizables o fuente deshabilitada se presentan como desconocido, nunca como riesgo cero.
- [x] Endpoints de ingesta manual protegidos con Bearer token configurado de al menos 32 caracteres y comparación en tiempo constante.
- [x] El cribado de fabricación de nieve no convierte una observación AEMET caducada en una indicación positiva de idoneidad ni en una decisión operativa.
- [x] Pruebas unitarias, de contrato, de integración PostgreSQL/PostGIS y E2E de escritorio/móvil ejecutadas en runners públicos aislados.

## Pendiente; no debe declararse aceptado

- [ ] Validación científica independiente y backtesting con observaciones originales suficientes. El motor físico continúa siendo experimental y no calibrado.
- [ ] Observaciones de espesor/SWE con soporte individual por pista; el parte sectorial de Aramón no es admisible como verdad-terreno ni como condición inicial por pista.
- [ ] Políticas operativas configurables y auditoría de cambios. No se han definido ni autorizado umbrales operativos de la estación.
- [ ] Identidad por usuario, roles y aislamiento multi-organización. La clave compartida de API no sustituye autenticación individual ni autorización por organización.
- [ ] Integración de la planificación de plantilla en la interfaz y gestión segura de credenciales de operador.
- [ ] Derechos comerciales y de redistribución verificados para cada proveedor y conjunto de datos usado en un producto comercial.
- [ ] Autorización escrita del Gobierno de Aragón para cualquier reproducción, transformación o explotación comercial del boletín de aludes; hasta entonces, la fuente debe permanecer deshabilitada en modo comercial.
- [~] Despliegue externo accesible: Render Free está `LIVE` y responde a `/api/health`; el keepalive de GitHub Actions confirma `scheduler_enabled=true`. Sin embargo, el último deployment es `c5a193b8` y `main` está en `5e3b3fcd`; los cambios posteriores no aparecen desplegados. No se ha validado en producción la nueva API/vista MET Norway.
- [~] Esquema de producción presente: 5 filas en `schema_migrations`, SHA-256 coincidentes con los cinco ficheros de migración, PostGIS instalado y columnas requeridas presentes. El verificador oficial `migrate.py --verify` no se ha ejecutado; por tanto, la migración de producción no se declara formalmente verificada.
- [~] Datos actuales de ambos centros: 90 intervalos nativos MET Norway persistidos por centro (modelo global ECMWF HRES, aprox. 9 km). Open-Meteo devolvió HTTP 429; existen 0 `weather_snapshot`, 0 filas horarias y 0 observaciones normalizadas. No hay demostración de predicciones por pista.
- [ ] Notificaciones push/email/SMS, entrega garantizada y SLA; el panel actual solo consulta mientras la interfaz está abierta.

## Estado — 24 de diciembre de 2026

**Prototipo experimental; MVP de producción/comercial todavía no aceptado.** `main` está en `5e3b3fcd`. Render Free sigue `LIVE` en el commit anterior `c5a193b8`; Neon Free contiene 2 centros, 147 pistas, 3 ejecuciones NWP y 558 valores NWP (base de datos aprox. 17 MB). MET Norway conserva 90 intervalos por centro, pero el motor no dispone de snapshots horarios ni observaciones normalizadas. Las tablas de forecast y predicción por pista siguen vacías. La respuesta de fusión incluye `decision_readiness=NOT_DECISION_READY`.

Los tests de CI demuestran comportamiento del código y de una base PostGIS efímera; no demuestran disponibilidad continua de fuentes externas, exactitud científica, derechos comerciales, entrega de notificaciones, migración oficial de producción ni operación con el último commit. El servicio desplegado y el código de `main` no están sincronizados.

No afirmar que el sistema predice apertura, garantiza espesores, mide nieve de pista, evalúa seguridad ni produce ahorros. La previsión meteorológica es modelada; las observaciones oficiales y el estado de apertura deben proceder de sus fuentes correspondientes.

No afirmar que el sistema predice apertura, garantiza espesores, mide nieve de pista, evalúa seguridad ni produce ahorros. La previsión meteorológica es modelada; las observaciones oficiales y el estado de apertura deben proceder de sus fuentes correspondientes.
