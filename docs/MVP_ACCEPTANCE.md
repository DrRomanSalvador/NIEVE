# NIEVE MVP acceptance

Actualización: 21 de diciembre de 2026.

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
- [x] Pruebas unitarias, de contrato y de integración PostgreSQL/PostGIS ejecutadas en runners públicos aislados.

## Pendiente; no debe declararse aceptado

- [ ] Validación científica independiente y backtesting con observaciones originales suficientes. El motor físico continúa siendo experimental y no calibrado.
- [ ] Observaciones de espesor/SWE con soporte individual por pista; el parte sectorial de Aramón no es admisible como verdad-terreno ni como condición inicial por pista.
- [ ] Políticas operativas configurables y auditoría de cambios. No se han definido ni autorizado umbrales operativos de la estación.
- [ ] Identidad por usuario, roles y aislamiento multi-organización. La clave compartida de API no sustituye autenticación individual ni autorización por organización.
- [ ] Integración de la planificación de plantilla en la interfaz y gestión segura de credenciales de operador.
- [ ] Derechos comerciales y de redistribución verificados para cada proveedor y conjunto de datos usado en un producto comercial.
- [ ] Despliegue externo accesible y prueba de extremo a extremo en producción. Railway permanece detenido; no se ha iniciado ni desplegado ningún recurso.
- [ ] Migraciones aplicadas y verificadas en la base de datos de producción.
- [ ] Demostración operativa con datos actuales de ambos centros, no fixtures de CI.

## Estado

**Prototipo backend validado; MVP de producción/comercial todavía no aceptado.** Los tests de CI demuestran comportamiento del código y de una base PostGIS efímera; no demuestran disponibilidad de fuentes externas, exactitud científica, derechos comerciales, migración de la base de producción ni operación en producción.

No afirmar que el sistema predice apertura, garantiza espesores, mide nieve de pista, evalúa seguridad ni produce ahorros. La previsión meteorológica es modelada; las observaciones oficiales y el estado de apertura deben proceder de sus fuentes correspondientes.
