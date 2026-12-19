# TANGIBLE_VALUATION — NIEVE

**Auditoría:** TASA-TANGIBLE  
**Fecha de corte:** 2026-12-19, 21:21 CET  
**Moneda:** EUR  
**Repositorio:** `aramonnieve/NIEVE` (privado)  
**SHA auditado de `main`:** `0d2fcbb0baff0d2c3dddb80ad0915116752b95f5`  
**SHA del deployment live consultado:** `0d2fcbb0baff0d2c3dddb80ad0915116752b95f5`  
**Rama de este informe:** `audit/tasa-tangible-20261219`

> Este informe separa evidencia observada, evidencia de código y elementos no verificados. Un check verde, una imagen construida o un servicio marcado Online no se consideran por sí mismos un producto funcional.

## 1. Resumen ejecutivo

**PRECIO TANGIBLE: 0 €**  
**RANGO TANGIBLE: 0–0 €**  
**MÓDULOS REALES: ninguno**  
**MÓDULOS PARCIALES: ninguno**  
**MÓDULOS A CERO COMO PRODUCTO: todos los módulos auditados.**

El SHA de `main` coincide con el SHA del deployment SUCCESS consultado. Railway muestra el servicio NIEVE Online con una réplica y Postgres Online. Esto acredita despliegue y estado de plataforma, no las respuestas funcionales de los endpoints ni la persistencia efectiva de registros de negocio.

El análisis estático encuentra una limitación funcional determinante: el catálogo contiene 147 pistas (101 Formigal y 46 Panticosa), pero `/api/stations` devuelve solo Formigal y `/api/pistes` acepta `resort`, no `station`, y rechaza cualquier estación distinta de Formigal. No existe una ruta `/api/forecast` en `backend/app/main.py`; las rutas de predicción existentes son `/api/predictions` y `/api/predictions/{piste_id}`, con el listado restringido a Formigal. Por tanto, la API solicitada para Panticosa no está implementada con el contrato pedido.

Las pruebas de pytest del SHA exacto terminaron con **657 passed y 15 skipped**. La regla de esta auditoría no admite skipped: la puerta TEST queda NO SUPERADA. La integración PostgreSQL tuvo ejecuciones con skipped y tests deseleccionados; no demuestra persistencia en la base de producción. No se encontró evidencia E2E completa y sin skipped en el SHA auditado.

La cadena de titularidad no está cerrada. `AUTHORS.md` declara al titular como reclamante de las obras originales que haya creado, pero no certifica titularidad exclusiva de todos los archivos, contribuciones, activos o dependencias. El SBOM declara expresamente que es parcial. El uso comercial de varias fuentes/datasets sigue condicionado o bloqueado. En consecuencia, no se puede afirmar que el activo completo sea transferible a un comprador.

No hay módulos que superen 5 puertas; no hay módulos REAL ni PARCIAL. Por la regla de valoración indicada, no se calculan horas de reposición para prototipos/código y no se reconoce valor residual transferible mientras no se demuestre la cadena de derechos.

## 2. SHA, entorno y discrepancias

### 2.1 GitHub

- Repositorio privado: `aramonnieve/NIEVE`.
- Rama por defecto: `main`.
- SHA actual de `main`, consultado en GitHub Branch API: `0d2fcbb0baff0d2c3dddb80ad0915116752b95f5`.
- El árbol Git inspeccionado corresponde a ese SHA.
- El commit contiene cambios de workflow, configuración de modo comercial, documentación de autoría y registros de evidencia. El mensaje del commit no se utiliza como prueba de que los claims del mensaje sean ciertos.

### 2.2 Railway

Proyecto: `tranquil-wholeness`  
Entorno: `production`  
Servicio: `NIEVE`  
Deployment live: `1d05f65a-fbb7-486c-9036-569031a5c5b9`  
Deployment creado: `2026-12-19T18:57:21.601Z`  
Estado de plataforma: `SUCCESS`  
Réplica: 1 running / 1 total  
Volumen de raster: `nieve-raster-storage`, 500 MB, montado en `/var/lib/nieve-raster`  
Dominio configurado: `nieve-production.up.railway.app:8000`  
Build: Dockerfile `backend/Dockerfile`; root directory vacío.

**Coincidencia:** el `meta.commitHash` del deployment live coincide con el SHA de `main`.

**Discrepancia histórica:** existe un deployment anterior fallido, `6185a777-57bc-4a27-8eeb-ea31182e74fc`, sobre el mismo SHA, por una configuración de root directory que apuntaba a una URL de GitHub. Posteriormente se creó el deployment SUCCESS con root directory vacío. El fallo anterior no se presenta como fallo del código actual.

**Cambios pendientes:** Railway muestra un patch STAGED (`4ab66c3f-9e5c-440b-b812-23f9220d4619`) con tres variables todavía no aplicadas:
- `AEMET_API_KEY`
- `CLMS_S3_ACCESS_KEY_ID`
- `CLMS_S3_SECRET_ACCESS_KEY`

No se consideran credenciales operativas ni integraciones activas. No se han leído ni reproducido valores secretos.

**Otros servicios:** Postgres y `nieve-db-backup-20261217` figuran Online. La existencia de servicio, volumen y backup no acredita restauración probada ni recuperación de datos de negocio.

## 3. Inventario técnico y ocho puertas

Convenciones:
- **P** = evidencia positiva disponible para esa puerta.
- **N** = no superada o no demostrada.
- **N/A** no se usa para elevar la puntuación: una puerta sin evidencia computa como no superada.
- La puerta TEST exige ejecución en el SHA exacto y cero skipped. Un resultado global con skipped no supera esta puerta.
- La puerta FUNCIÓN exige respuesta real del endpoint/flujo; el código del handler no basta.
- La puerta PERSISTENCIA exige escritura y lectura de vuelta demostradas; disponer de PostgreSQL o de funciones SQL no basta.
- LICENCIA y TRANSFERENCIA exigen derechos suficientes para entregar el módulo a un tercero.

| Módulo | Código y líneas | Imports / dependencias principales | Test en SHA exacto | Endpoint / función | Persistencia | Licencia y transferencia | Puertas P/B/R/T/F/Ps/L/Tr | Semáforo |
|---|---|---|---|---|---|---|---:|---|
| Backend FastAPI | `backend/app/main.py` — 1.188 líneas; `mvp_production_routes.py` — 511 | FastAPI, Pydantic, httpx, módulos internos, psycopg | pytest global: 657 passed, 15 skipped; no supera regla cero-skipped | Handlers existen; respuestas HTTP no capturadas | Funciones de persistencia existen; lectura/escritura live no demostrada | LICENSE propietaria; AUTHORS no certifica cadena completa | 3/8 | PROTOTIPO |
| Frontend | `frontend/app.js` — 1.314; `public-data.js` — 691; HTML/CSS adicionales | JavaScript nativo, Leaflet/recursos frontend | No hay E2E limpio, sin skipped, acreditado para este SHA | Servido por la aplicación; no se obtuvo respuesta/render real en esta sesión | No aplica como almacén; no aporta persistencia de negocio demostrada | Derechos del conjunto de activos y dependencias no cerrados | 3/8 | PROTOTIPO |
| PostgreSQL/PostGIS | `backend/app/db.py` — 1.014; `continuous_store.py` — 143; `database/init.sql` — 177 | psycopg 3.2.5, PostGIS, migraciones SQL | Integración aislada con skipped/deselected; no prueba de persistencia live | Servicio Railway Online; no se ejecutó transacción de negocio live | No se verificó insert + select tras reinicio/despliegue | Licencias de terceros separadas; IP/transferencia del conjunto sin certificar | 3/8 | PROTOTIPO |
| Motor de nieve | `backend/app/engine.py` — 431; `weather.py` — 274 | NumPy, httpx, predictor interno | `test_engine.py` está en el árbol; suite global con 15 skipped | Engine importado por FastAPI; no se capturó predicción real del endpoint | `persist_predictions` existe; persistencia real de predicción no probada | El propio módulo se describe experimental y no calibrado; derechos globales sin cerrar | 3/8 | PROTOTIPO |
| multilayer_snowpack | `backend/app/multilayer_snowpack.py` — 543 | Python estándar, dataclasses, math | `test_multilayer_snowpack.py` — 334 líneas; suite global no cumple cero-skipped | El docstring declara que está aislado del predictor de producción | No se acredita persistencia | Derechos de código dentro de la cadena global no acreditados | 1/8 | CÓDIGO |
| NieveOps | `backend/app/operations_planning.py` — 419 | Python, FastAPI, Pydantic | `test_operations_planning.py` — 222 líneas; suite global con skipped | Router `/api/v1/operations`; estimador de histórico por día de semana | El parser CSV declara intake no persistente | Titularidad/transferencia global no acreditada | 3/8 | PROTOTIPO |
| Catálogo de pistas | `backend/app/catalog.py` — 187 | Dataclass; importado por FastAPI | No se acredita test de catálogo sin skipped | 147 entradas estáticas; endpoint no expone Panticosa correctamente | No hay catálogo completo verificado en PostGIS | Nombres/dificultades transcritos de parte Aramón; reutilización comercial no autorizada | 3/8 | PROTOTIPO |
| AEMET | `aemet_open_data.py` — 209; `aemet_mountain.py` — 170; `aemet_station_observations.py` —  aprox. 8,7 KB | httpx, API key, parser HTML/JSON | Tests de adaptadores presentes; suite global con skipped | Rutas de observación definidas; no se obtuvo respuesta real en producción | No se acreditó escritura/lectura de snapshot AEMET live | Marco general de reutilización identificado; condiciones por producto y clave pendientes. La clave está STAGED | 3/8 | PROTOTIPO |
| ECMWF Open Data | `ecmwf_open_data.py` — 679 | ecmwf-opendata, eccodes, GRIB2, filesystem | `test_ecmwf_open_data.py` — 573 líneas; suite global con skipped | El docstring declara que los datos descargados no alimentan el predictor de producción | No se acredita flujo completo de descarga → persistencia → predictor | Subconjunto Open Data CC BY 4.0 según registro; atribución y disclaimer. Licencia no prueba integración | 2/8 | CÓDIGO |
| Sentinel-2 | `public_sentinel2.py` — 361 | httpx, NumPy, STAC, COG | `test_public_sentinel2.py` — 140 líneas; suite global con skipped | Ruta pública de snow-cover definida; no se capturó respuesta live | No se demostró persistencia de un producto Sentinel real | Datos Sentinel aplicables con atribución; no acredita todos los activos/derivados | 3/8 | PROTOTIPO |
| CLMS | `clms_raster_ingestion.py` — 608; `clms_hr_wsi.py` — 14.689 bytes | httpx, rasterio, psycopg/continuous_store, S3 | `test_clms_raster_ingestion.py` — 148 líneas; suite global con skipped | `/status` y `/run` definidos; no se verificó ejecución live. Credenciales S3 STAGED | Código de escritura a continuous_store; ningún raster persistido y recuperado demostrado | Política CLMS abierta con atribución, pero ficha/versión/QA del producto concreto pendientes | 3/8 | PROTOTIPO |
| SAIH | `saih_telenivometers.py` — 293; `saih_snow_stations.py` — 2.013 bytes | httpx, HTML parser, zona horaria | Test de parser presente; suite global con skipped | Ruta de telenivómetros definida; no se capturó feed live | Resúmenes JSON locales no prueban persistencia de series brutas | Derechos de reutilización de la exportación concreta no acreditados | 3/8 | PROTOTIPO |
| ERHIN | `erhin_historical_acquisition.py` — 317; `erhin_historical_ingest.py` — 90; `erhin_historical_api.py` — 74; módulos MITECO adicionales | Python, HTTP, PDF/GIS, hashes, psycopg | Tests de adquisición/ingesta presentes; suite global con skipped | Endpoints de cobertura/campañas y archivos locales; no se probó una ingestión completa en producción | El manifiesto de adquisición y datos versionados no equivalen a series persistidas en DB | Cartografía MITECO especificada con atribución; informes/campañas/telemetría tienen condiciones separadas | 3/8 | PROTOTIPO |
| CNIG/IGN MDT05 | `public_dem.py` — 325 | httpx, NumPy, WCS, raster | `test_public_dem.py` en el árbol; suite global con skipped | Endpoint de consulta definido; no se verificó raster live en producción | El manifiesto registra probe de dos ventanas, pero NO_INTEGRADA | CC-BY-4.0 para el producto indicado; atribución requerida | 3/8 | PROTOTIPO |
| ZIP comercial NIEVE | `scripts/package.sh` — 22; `check_commercial_zip.sh` — 22 | bash, zip, grep, sha256sum | No hay artefacto ZIP NIEVE validado en el SHA | `package.sh` empaqueta `csv-audit-v1.0.0`, no el producto NIEVE | No aplica | No existe paquete NIEVE entregable con derechos/allowlist/SBOM verificados | 1/8 | CÓDIGO |
| SBOM | `SBOM.json`; `SBOM_STATUS.md` — 14 | CycloneDX declarado; inventario directo | No hay SBOM completo generado desde build limpio exacto | No es una función de producto | No aplica | El propio estado declara inventario parcial directo y no apto como clearance | 1/8 | CÓDIGO |
| Seguridad | `scripts/claim_lint.py`, `provenance_lint.py`, `protected_files_guard.py`, configuración Gitleaks y workflows | Python, Gitleaks, GitHub Actions | Check de policy PASS; no equivale a auditoría de seguridad completa ni elimina skipped de pytest | No es un módulo funcional de usuario | No aplica | La revisión de IP/dependencias permanece incompleta | 1/8 | CÓDIGO |

**Leyenda de puertas en la tabla:** P = código; B = build; R = runtime; T = test sin skipped; F = función real; Ps = persistencia; L = licencia; Tr = transferencia. El conteo es deliberadamente conservador: solo se cuentan puertas respaldadas por evidencia directa. Las clasificaciones PROTOTIPO/CÓDIGO no generan valor de producto.

### Observaciones de inventario

- `catalog.py` declara expresamente que no existen longitudes ni geometrías GPS disponibles y que las cotas numéricas son proxies internos no verificados.
- `engine.py` se describe como modelo experimental y no calibrado.
- `multilayer_snowpack.py` se describe expresamente como aislado del predictor de producción; no es una capa activa del producto live.
- `operations_planning.py` es un baseline histórico de día de semana, no un modelo de demanda meteorológica entrenado ni validado. La salida requiere datos y estándares del cliente.
- `ecmwf_open_data.py` declara que las descargas no se incorporan al predictor de producción.
- `public_sentinel2.py` limita el resultado a clasificación de cobertura satelital; no lo presenta como espesor de nieve, SWE ni operatividad de pista.
- `MANIFEST.yaml` marca el inventario OSM de geometrías como NO_INTEGRADA. El MDT05 CNIG figura como probe de dos ventanas, no integrado.
- Los ficheros ERHIN/SAlH versionados son manifests, campañas, cobertura o resúmenes; no deben equipararse automáticamente a series completas de observación de campo.

## 4. Pruebas y llamadas solicitadas

### 4.1 CI en el SHA exacto

GitHub devolvió cuatro check runs para el SHA auditado:
- `test`: check run `155903615969`, conclusión SUCCESS. El log contiene: **657 passed, 15 skipped, 12 warnings**. No supera el criterio de cero skipped.
- `postgres-integration`: check run `155903616182`, conclusión SUCCESS. Los logs contienen ejecuciones con **10 passed, 6 skipped, 656 deselected** y otras con skipped/deselected. No acredita una suite integral sin skipped.
- `postgis-schema-integration`: check run `155903616240`, conclusión SUCCESS. Incluye pruebas aisladas de migración/ready, algunas con skipped/deselected; no es persistencia de datos de negocio en producción.
- `policy`: check run `155903616040`, conclusión SUCCESS. Verifica política de ejecución gratuita, no producto.

También aparece un workflow `mvp.yml` ejecutado en el SHA exacto, run `50531679137`, conclusión FAILURE. No se atribuye causa concreta porque el detalle de jobs de ese run no quedó disponible en la respuesta consultada.

**Resultado de prueba:** TEST no superada según la regla del encargo, porque el suite principal tiene 15 skipped y la integración PostgreSQL tiene skipped/deselected. No se declara E2E PASS: no se dispone de una ejecución E2E limpia, completa y sin skipped en este SHA.

### 4.2 Build y runtime

- El log del job `test` incluye la construcción de la imagen Docker `nivoformigal:ci`; finaliza con imagen exportada.
- El deployment Railway del SHA exacto está SUCCESS.
- Railway reporta NIEVE Online, 1/1 réplica running; Postgres Online.
- Estos datos permiten marcar BUILD y RUNTIME para la aplicación contenedora como evidencia de infraestructura. No sustituyen la puerta FUNCIÓN.

### 4.3 HTTP: código y cuerpo

**No se completó ninguna de las seis peticiones HTTP en esta sesión.** El navegador de consulta no pudo acceder a los endpoints de la API y el entorno de shell no pudo resolver el host de Railway. No se inventan códigos ni cuerpos.

| Petición solicitada | Código HTTP observado | Cuerpo observado | Estado |
|---|---:|---|---|
| `GET /api/health` | N/E | N/E | No ejecutada |
| `GET /api/stations` | N/E | N/E | No ejecutada |
| `GET /api/pistes?station=formigal` | N/E | N/E | No ejecutada |
| `GET /api/pistes?station=panticosa` | N/E | N/E | No ejecutada |
| `GET /api/forecast?station=formigal` | N/E | N/E | No ejecutada |
| `GET /api/forecast?station=panticosa` | N/E | N/E | No ejecutada |

N/E significa no ejecutado, no equivale a HTTP 0, 404 ni 500.

### 4.4 Hallazgos estáticos que afectan a esas peticiones

- `/api/health` existe en el código y devuelve un objeto con `status`, `mode`, `model_version`, `build_sha` y estado de persistencia. El cuerpo real del deployment no se obtuvo.
- `/api/stations` devuelve una lista con un único elemento: `formigal`.
- `/api/pistes` define `resort: str = "formigal"`, no un parámetro `station`. Valida que el resort sea Formigal; cualquier otro valor produce HTTPException 422. Por tanto, las dos URLs con `?station=...` no expresan el contrato de consulta previsto; el parámetro `station` no es leído por ese handler.
- El catálogo estático contiene 101 pistas de Formigal y 46 de Panticosa, pero el handler `/api/pistes` no permite servir Panticosa.
- No hay decorador `/api/forecast` en `main.py`. Las rutas de predicción disponibles son `/api/predictions` y `/api/predictions/{piste_id}`. La ruta de listado exige `resort` con patrón `^formigal$`; Panticosa no está admitida por ese contrato.

Estas conclusiones proceden del código en el SHA, no de respuestas HTTP observadas. No se les asigna un status code ficticio.

## 5. Semáforo

| Clasificación | Módulos |
|---|---|
| REAL (8/8) | Ninguno |
| PARCIAL (5–7/8) | Ninguno |
| PROTOTIPO (3–4/8) | Backend FastAPI, frontend, PostgreSQL/PostGIS, motor de nieve, NieveOps, catálogo, AEMET, Sentinel-2, CLMS, SAIH, ERHIN, CNIG |
| CÓDIGO (1–2/8) | multilayer_snowpack, ECMWF Open Data, ZIP comercial NIEVE, SBOM, seguridad |
| CERO (0/8) | Ningún módulo sin código identificable; todos los anteriores tienen al menos artefactos de código. Su valor como producto es, no obstante, 0 €. |

**Módulos a cero como producto:** todos los módulos de la tabla de inventario. Ninguno alcanza el mínimo de 5 puertas requerido para PARCIAL. La etiqueta CERO de producto no significa que el repositorio esté vacío; significa que no hay un módulo tasable como producto bajo las reglas solicitadas.

## 6. Reposición

Regla aplicada: solo se estiman horas para módulos REAL o PARCIAL. No existen módulos en esas categorías.

| Concepto | Horas mínimas | Horas probables | Horas máximas | Tarifa |
|---|---:|---:|---:|---:|
| Reposición reconocible según regla (REAL/PARCIAL) | 0 | 0 | 0 | 350–450 €/jornada |

**Valor de reposición reconocido en esta tasación: 0 €.**

No es una estimación del coste de terminar NIEVE. Es el resultado de excluir prototipos, código aislado y componentes bloqueados, tal como exige el encargo. No se asignan horas a funcionalidades no verificadas.

## 7. Transmisión

Factores aplicados al valor técnico reconocido. La multiplicación no convierte en transferible un activo cuyos derechos no están acreditados.

| Factor | Valor | Evidencia y motivo |
|---|---:|---|
| IP | 0,00 | `AUTHORS.md` no certifica titularidad exclusiva de todos los ficheros, colaboradores, contribuciones, dependencias o activos. La licencia propietaria es una reserva declarada, no prueba de cadena de titularidad. |
| Datos | 0,00 | Parte Aramón sin permiso comercial; SAIH y ERHIN de campo con condiciones específicas pendientes; AEMET/CLMS condicionados por producto; fuentes aún no integradas. |
| Validación | 0,00 | No hay backtest independiente de cinco temporadas acreditado; el propio script falla cerrado si el dataset independiente no existe. No hay validación de apertura de pistas. |
| Distribución | 0,10 | Existe un dominio público configurado y un deployment en Railway; no hay evidencia de respuesta HTTP, usuarios, clientes o distribución comercial. |
| Producción | 0,10 | Una réplica y Postgres aparecen Online, con volumen; no hay prueba de health HTTP, flujo completo, restauración ni persistencia real de datos de negocio. |

**Factor compuesto:** 0,00.  
**Valor de transmisión:** 0 €.

## 8. Valor comercial y precio

- Clientes, contratos e ingresos acreditados en esta auditoría: ninguno.
- Valor comercial por ingresos/contratos: **N/D**.
- Producto comercial liberado y transferible: **no acreditado**.
- Precio comercial actual: **0 €**.
- Valor residual: **0 €**, porque no se ha probado que el código completo sea transferible por quien lo ofrece.
- Valor técnico reconocido: **0 €**, porque no hay módulos REAL/PARCIAL.
- Valor de transmisión: **0 €**.

| Magnitud | Valor |
|---|---:|
| Valor residual | 0 € |
| Valor técnico | 0 € |
| Valor de transmisión | 0 € |
| Valor comercial | N/D; precio comercial actual 0 € |
| **Precio tangible central** | **0 €** |
| **Rango tangible** | **0–0 €** |

No se utiliza una valoración anterior, una expectativa de piloto, un precio objetivo, un coste hundido ni una oportunidad futura como ancla.

## 9. Cero explícito por módulo

| Módulo | Valor de producto reconocido | Motivo decisivo |
|---|---:|---|
| Backend FastAPI | 0 € | TEST con skipped; funciones HTTP live no capturadas; persistencia live y transferencia no demostradas |
| Frontend | 0 € | Sin E2E completo y sin prueba real de render/flujo en el SHA |
| PostgreSQL/PostGIS | 0 € | DB online e integración aislada no prueban persistencia real de negocio en producción |
| Motor de nieve | 0 € | Modelo declarado experimental/no calibrado; sin predicción real observada ni validación independiente |
| multilayer_snowpack | 0 € | Aislado del predictor de producción |
| NieveOps | 0 € | Baseline histórico no validado, requiere datos/estándares del cliente y no persiste |
| Catálogo | 0 € | Panticosa no accesible por la API; geometrías/cotas/longitudes no verificadas; derechos Aramón no acreditados |
| AEMET | 0 € | Clave STAGED, integración live no demostrada y condiciones de producto pendientes |
| ECMWF | 0 € | Adaptador no alimenta el predictor de producción |
| Sentinel-2 | 0 € | Clasificación satelital no equivale a profundidad; dataset real persistido y flujo live no demostrados |
| CLMS | 0 € | Credenciales STAGED; raster live persistido/recuperado no demostrado |
| SAIH | 0 € | Reutilización de la exportación concreta no acreditada; series persistidas no demostradas |
| ERHIN | 0 € | Datos/series de campo con derechos y cobertura separados; no hay ingestión live completa probada |
| CNIG | 0 € | Probe registrado, dataset marcado no integrado |
| ZIP comercial NIEVE | 0 € | El script existente empaqueta CSV-Audit, no un ZIP comercial NIEVE verificado |
| SBOM | 0 € | Inventario parcial directo, no SBOM completo del build entregable |
| Seguridad | 0 € | Checks puntuales no equivalen a auditoría completa ni resuelven IP/SBOM |

## 10. Anexos y referencias de evidencia

- GitHub main: https://github.com/aramonnieve/NIEVE/tree/main
- SHA auditado: https://github.com/aramonnieve/NIEVE/commit/0d2fcbb0baff0d2c3dddb80ad0915116752b95f5
- Check run pytest: https://github.com/aramonnieve/NIEVE/actions/runs/50526625611/job/155903615969
- Check run PostgreSQL: https://github.com/aramonnieve/NIEVE/actions/runs/50526625611/job/155903616182
- Check run PostGIS: https://github.com/aramonnieve/NIEVE/actions/runs/50526625611/job/155903616240
- Check run policy: https://github.com/aramonnieve/NIEVE/actions/runs/50526625664/job/155903616040
- Workflow mvp fallido: https://github.com/aramonnieve/NIEVE/actions/runs/50531679137
- Railway deployment: `1d05f65a-fbb7-486c-9036-569031a5c5b9`
- `AUTHORS.md`: derechos de autor reclamados y límites expresos de la auditoría de contribuciones.
- `LICENSE`: reserva propietaria; no prueba por sí sola la cadena de titularidad.
- `DATA_LICENSES.md`: matriz de condiciones comerciales por fuente.
- `data/MANIFEST.yaml`: estado de integración, hashes, CRS y cobertura por dataset.
- `data/SOURCES_REGISTRY.yaml`: gates y estados por proveedor.
- `SBOM_STATUS.md`: SBOM incompleto reconocido por el propio repositorio.
- `backend/app/main.py`: contratos reales de health, stations, pistes y predictions.
- `backend/app/catalog.py`: 147 entradas; 101 Formigal, 46 Panticosa; geometrías y cotas no verificadas.
- `backend/app/engine.py`: descripción de modelo experimental/no calibrado.
- `backend/app/multilayer_snowpack.py`: aislamiento explícito del predictor de producción.
- `backend/app/operations_planning.py`: baseline histórico no validado y límites operativos.
- `backend/app/ecmwf_open_data.py`: descargas ECMWF no conectadas al predictor de producción.
- `backend/app/public_sentinel2.py`: cobertura satelital, no profundidad/SWE/operatividad.

---

**Conclusión del auditor:** con la evidencia accesible y comprobada para el SHA exacto, NIEVE es un repositorio con aplicación desplegada, base de datos provisionada, módulos de código y pruebas automatizadas parcialmente satisfactorias. No queda demostrado un producto funcional, científicamente validado, comercialmente licenciado y transferible que supere las puertas fijadas. El precio tangible actual bajo este criterio es **0 €**.

**Límite de esta ejecución:** no se pudieron completar las seis llamadas HTTP solicitadas ni ejecutar una instalación limpia/pytest/E2E fuera de CI en esta sesión. El informe no sustituye esas pruebas; registra su ausencia como puerta no superada.
