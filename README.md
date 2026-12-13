# NivoFormigal — NivoFusion-Pyrenees 0.6.1

Prototipo experimental para estudiar la evolución física simplificada del manto nivoso y la continuidad potencial de las pistas de **Formigal y Panticosa**. Incluye API FastAPI, interfaz web, catálogo sectorial de 147 entradas, simulación Monte Carlo y fuentes meteorológicas demo/Open-Meteo.

> **Estado del producto y científico.** NivoFusion no es un sistema operativo de estación, no está validado científicamente y no estima la probabilidad real de apertura de una pista. Las probabilidades y cuantiles son resultados de un modelo simplificado no calibrado. No utilizar para apertura/cierre, seguridad, rescate, gestión de remontes ni decisiones de explotación.

## Inicio rápido con Docker

Requisitos: Docker Engine y Docker Compose v2.

```bash
git clone https://github.com/DrRomanSalvador/NIEVE.git
cd NIEVE
cp .env.example .env
docker compose up --build
```

- Aplicación: http://localhost:8000
- Documentación OpenAPI: http://localhost:8000/docs
- Salud de API: http://localhost:8000/api/health
- Metadatos y límites de datos: http://localhost:8000/api/metadata
- Observaciones Aramón (estado, fecha, espesores sectoriales): http://localhost:8000/api/observations/snow/latest
- Estado de integración de fuentes: http://localhost:8000/api/sources

Detener servicios: `docker compose down`. Borrar también el volumen persistente de PostgreSQL: `docker compose down -v`.



**Readiness de persistencia.** Los endpoints GET `/api/health` y `/health` incorporan una comprobación independiente y no destructiva: `SELECT 1`, presencia de PostGIS en `pg_extension`, disponibilidad en `pg_available_extensions` y existencia de las ocho tablas requeridas para snapshots, predicciones y observaciones. No ejecutan `_initialize_locked()`, DDL, siembras ni escrituras. La respuesta distingue `not_checked`, `ready`, `no_postgis_available`, `schema_missing` y `connection_error`; incluye `last_checked_at` y un detalle sin credenciales ni mensajes SQL sensibles. `schema_missing` también identifica tablas ausentes.

**Validación de persistencia en CI (run #400, SHA `3dba3463dd422c9be796bd35a2527f36297dfc00`).** La suite general terminó con 142 pruebas correctas y 5 omitidas. La integración con PostgreSQL 16 terminó con 7 pruebas correctas. Un job independiente con `postgis/postgis:16-3.4` ejecutó `database/init.sql` dos veces sin error, verificó las ocho tablas, seis índices, restricciones de predicciones/observaciones y `piste.geom = LineString, SRID 4326`, y terminó con 7 pruebas correctas. Playwright terminó con 1 prueba correcta (11,7 s). Estos resultados son de CI aislado; no son pruebas de escritura ni de readiness en producción.

**Producción antes del despliegue de esta revisión.** El último GET de `/api/health` en la versión desplegada respondió HTTP 200 con `persistence.state=degraded`, `mode=waiting_for_postgis` y `last_checked_at=null`; ese estado no permite concluir si PostGIS está instalado o disponible. El alias `/health` todavía respondía HTTP 404 en esa versión. La readiness de producción con el nuevo probe queda pendiente del despliegue automático y de un GET posterior. No se han ejecutado predicciones ni escrituras de prueba en producción.

La base PostGIS se inicia mediante Docker Compose. La escritura del snapshot meteorológico es transaccional y bloquea la simulación con HTTP 503 si la persistencia requerida no está disponible. Las pruebas PostgreSQL de CI cubren inserción de 336 filas, rollback inducido en la fila 168 sin registros huérfanos, concurrencia con dos conexiones independientes e idempotencia. La validación completa del esquema se realiza en el job PostGIS separado. La imagen de Postgres utilizada por CI no demuestra qué extensiones tiene el servicio de producción. Si ya existe un volumen `pgdata` de una versión anterior, los scripts de inicialización no se ejecutan otra vez automáticamente; para aplicar el esquema ampliado en un entorno local, ejecuta `docker compose exec -T db psql -U nivo -d nivoformigal < database/init.sql`.

## Alcance del catálogo (Fase 2)

El catálogo contiene 147 nombres de pistas/itinerarios transcritos de la información pública de Aramón y agrupados por sector:

| Estación | Sector | Entradas |
|---|---|---:|
| Formigal | Sextas–Tres Hombres | 22 |
| Formigal | Izas–Sarrios | 34 |
| Formigal | Anayet | 29 |
| Formigal | Portalet | 16 |
| Panticosa | Sabocos | 16 |
| Panticosa | Petrosos | 30 |
| **Total** | | **147** |

**Procedencia y calidad de los metadatos:**

- Nombre y dificultad: transcripción del parte público de nieve de Aramón. La información del operador puede cambiar; no existe sincronización automática ni se garantiza que el inventario esté actualizado en tiempo real.
- Sector: clasificación sectorial del catálogo.
- Cotas `upper_m` / `lower_m`: valores altitudinales heredados por entrada, no cotas topográficas verificadas de cada pista. Se conservan únicamente como aproximaciones internas no verificadas del motor. No deben interpretarse como dato oficial.
- Longitud observada/documentada: no disponible (`null`). Para un término heurístico del motor se usa internamente un proxy de 1000 m cuando falta la longitud; no es una longitud estimada ni atribuible a la pista. El motor utiliza internamente un proxy de 1000 m cuando falta la longitud para calcular un término heurístico; no es una longitud estimada ni observada.
- Geometría GPS: no disponible. No se han inventado trazados ni coordenadas.
- Cota general del dominio publicada por Aramón: 1.145–2.265 m. Es un rango de toda la estación, no cotas de inicio/fin de cada pista.
- La API `/api/pistes` devuelve por separado procedencia de nombre/dificultad, estado de cotas y disponibilidad geométrica.

Fuente de catálogo: [Parte de nieve de Aramón](https://www.aramon.com/formigal-panticosa/partes/parteNieve). La ficha y cartografía general del dominio están en [Formigal-Panticosa](https://www.aramon.com/formigal-panticosa/conoce-la-estacion-formigal-panticosa.html?cat=38). No se ha extraído de esas páginas una geometría GIS utilizable por pista.

## Motor físico experimental (Fase 1)

- Balance horario simplificado con dos compartimentos: SWE de hielo y agua líquida retenida.
- Aportes de nieve sólida, lluvia sobre nieve, fusión, recongelación y drenaje por encima de una capacidad de retención parametrizada.
- Fusión mediante proxy de grados-día y radiación de onda corta; no es un balance energético completo.
- Rain-on-Snow (ROS) contabilizado cuando la lluvia cae sobre un manto existente durante el paso horario.
- Ensemble Monte Carlo reproducible, P10/P50/P90 y cinco horizontes: 24 h, 48 h, 72 h, 7 días y 14 días.
- Validación estricta de campos meteorológicos requeridos, longitud de serie, valores finitos y no negatividad de flujos.
- Separación entre continuidad física modelizada y estado operativo desconocido.

La contabilidad de masa es más explícita que en versiones anteriores, pero el modelo sigue siendo de una sola capa. La consistencia interna y los tests no constituyen validación con observaciones reales.

## Transparencia operativa y confianza (Fase 3)

La interfaz distingue expresamente:

1. **Continuidad física:** frecuencia de miembros del ensemble que cumplen umbrales heurísticos de SWE, espesor y ROS severo.
2. **Apertura operativa:** desconocida. No se infiere a partir de la continuidad física y no existe feed oficial integrado de pistas, remontes, trabajos o incidencias.
3. **Confianza:** baja / no validada. Los cuantiles describen la distribución simulada; no son intervalos empíricos calibrados ni garantías de cobertura.

La interfaz informa de SWE inicial sintético, cotas proxy no verificadas, ausencia de geometría GPS y principales fuentes de incertidumbre. Las alertas son avisos de cribado derivados del modelo, no alertas oficiales de Aramón.

## Observaciones del manto (0.6.0 — Iteración 1)

Se incorpora un adaptador HTTP de lectura del parte diario público de Aramón. La ruta `GET /api/observations/snow/latest` expone la fecha de emisión, antigüedad, estado de frescura, huella SHA-256 del HTML y observaciones sectoriales aceptadas. El adaptador solo acepta pares numéricos etiquetados explícitamente como `Espesor de la nieve`, atribuibles sin ambigüedad a uno de los seis sectores del catálogo. Rechaza valores sin fecha, partes de más de 36 horas, valores ambiguos, cifras sin etiqueta y cifras sin atribución sectorial. Las consultas correctas se almacenan en una caché de proceso de 10 minutos; todavía no se archivan en PostGIS.

**La observación es sectorial, no pista a pista.** Cuando existe un rango fresco para el sector de una pista, el motor inicializa el ensemble con espesores muestreados uniformemente dentro del mínimo/máximo comunicado. Convierte ese espesor a SWE usando una distribución de densidad asumida por el modelo (kg/L); por tanto, el SWE resultante es estimado, nunca observado. La asignación uniforme dentro del rango es una hipótesis de incertidumbre y no una distribución espacial medida. Si no hay observación sectorial fresca y no ambigua, el motor mantiene el prior sintético anterior y lo etiqueta expresamente. No se reutiliza el último parte conocido como si fuera actual.

La página oficial consultada durante esta iteración indicaba un parte emitido el 3 de diciembre de 2026 y no mostraba espesores numéricos utilizables; ese parte queda descartado por antigüedad. La disponibilidad del adaptador no significa que haya una observación vigente en cada ejecución. El endpoint permite verificarlo. La fuente puede cambiar su HTML y el parser fallará de forma cerrada ante cambios que impidan extraer valores fiables. La autorización/condiciones de reutilización automatizada deben revisarse antes de un despliegue sostenido.

Infonieve se incorpora al registro de fuentes para el futuro backfill histórico, pero aún no se descarga ni procesa su histórico. Sus estadísticas meteorológicas derivadas de previsiones no se tratarán como mediciones de nieve.

## Arquitectura de datos futuros (Fase 4)

Se incorpora un contrato de observación normalizada en `backend/app/ingestion.py` y una zona de aterrizaje en `database/init.sql`:

- Fuentes contempladas: Aramón, Infonieve, AEMET, SAIH, Open-Meteo y carga manual.
- Cada registro requiere fuente, identificador original, estación, variable, unidad, marcas temporales con zona horaria, estado de calidad, referencia de términos/licencia y huella SHA-256 del payload.
- Se impide la reutilización del mismo identificador de registro dentro de una fuente.
- Los registros se diseñan para conservar procedencia y permitir revisión de calidad antes de su uso.
- Los proveedores están registrados como deshabilitados.

**Solo está desplegado el adaptador de lectura del parte diario de espesores de Aramón.** No se descargan observaciones nivológicas de AEMET/SAIH, inventarios operativos de Aramón ni históricos de Infonieve. Open-Meteo se consulta directamente como proveedor meteorológico para la predicción; no se persiste como histórico. La existencia de los contratos y tablas no equivale a una integración funcional.

## Fuentes meteorológicas

- `demo`: serie sintética generada por el propio proyecto; sirve para comprobar el flujo de software, no es una previsión.
- `open_meteo`: consulta la [Forecast API de Open-Meteo](https://open-meteo.com/en/docs) en una coordenada representativa por estación. No es un modelo meteorológico propio ni un ensemble independiente de alta resolución por pista.

La aplicación requiere una serie de 336 pasos horarios para calcular los cinco horizontes. No aplica corrección orográfica por pista, downscaling ni asimilación de observaciones nivológicas locales.

## API

- `GET /api/health`
- `GET /api/metadata`
- `GET /api/sources` (estado real de integración de cada proveedor)
- `GET /api/stations`
- `GET /api/pistes?resort=formigal|panticosa`
- `GET /api/predictions/{piste_id}?mode=demo|open_meteo`
- `GET /api/predictions?resort=formigal|panticosa&mode=demo|open_meteo`
- `GET /api/alerts?resort=formigal|panticosa&mode=demo|open_meteo`

## Configuración

Variables principales en `.env`:

| Variable | Función |
|---|---|
| `DATA_MODE` | `demo` u `open_meteo` |
| `OPEN_METEO_BASE_URL` | Endpoint de Forecast API |
| `DATABASE_URL` | Conexión PostgreSQL utilizada por la capa de persistencia |
| `MONTE_CARLO_MEMBERS` | Número de miembros del ensemble (por defecto 500; máximo 5000) |

No introducir credenciales reales en el repositorio. La contraseña incluida en el Compose es únicamente de desarrollo local y debe sustituirse antes de cualquier despliegue compartido.

## Pruebas

```bash
cd backend
pip install -r requirements.txt
pytest -q
```

Las pruebas cubren invariantes del motor, partición de precipitación, retención/drenaje, ROS, cuantiles, reproducibilidad, entradas inválidas, parser de Aramón (fecha, frescura, sector y rechazo de cifras ambiguas), inicialización con espesor observado y contratos de ingesta. CI valida también la configuración de Docker Compose y construye la imagen de API.

Los tests no comprueban precisión nivológica, calibración probabilística ni integración de proveedores externos.

## Limitaciones vigentes

1. **Observaciones de nieve parciales:** solo se asimilan rangos de espesor sectoriales de Aramón cuando el parte tiene fecha, está actualizado (máximo 36 h) y el parser puede atribuirlos sin ambigüedad. Si no, el estado inicial sigue siendo sintético. No hay observaciones pista a pista ni SWE medido. El SWE derivado usa un prior de densidad.
2. **Modelo de una capa:** no resuelve estratigrafía, metamorfismo detallado, asentamiento físico, percolación multicapa, balance energético completo, viento/transporte, avalanchas ni interacción suelo-nieve.
3. **Cotas:** los valores de entrada son proxies sectoriales no verificados por pista. Pueden sesgar la corrección térmica y los umbrales del modelo.
4. **Geometría y longitud:** no hay GPS, GIS ni perfil longitudinal. La simulación por pista no representa la variabilidad espacial real de su recorrido.
5. **Densidad y precipitación:** se usan parametrizaciones; la fase se aproxima con temperatura del aire y no con perfiles verticales/humedad o temperatura húmeda observada.
6. **Fusión y ROS:** coeficientes y umbrales heurísticos sin calibración local.
7. **Meteorología:** una coordenada representativa por estación; sin downscaling orográfico ni contraste sistemático entre modelos.
8. **Horizontes largos:** 7 y especialmente 14 días tienen incertidumbre elevada y uso exploratorio.
9. **Operación:** no hay feed oficial actual o histórico de apertura, remontes, cierres, trabajos o incidencias.
10. **Ingesta y persistencia:** Aramón tiene un adaptador de lectura sectorial en vivo con caché en memoria; no hay backfill de Infonieve, adaptadores AEMET/SAIH, pipeline persistente de calidad ni almacenamiento de observaciones desde la API.
11. **Validación:** no hay backtesting temporal, calibración, validación fuera de muestra, métricas Brier/CRPS ni evaluación de fiabilidad.
12. **Seguridad de explotación:** no modela estabilidad del manto, peligro de aludes, rescate ni seguridad de pistas.

## Qué permitiría avanzar con datos públicos y autorizados

Los datos públicos pueden ayudar a obtener meteorología, parte de nieve, cartografía publicada y algunos registros hidrológicos. Para convertirlos en una integración fiable aún hacen falta: permisos y condiciones de reutilización claros; identificadores persistentes; metadatos de estación y control de calidad; formatos históricos; correspondencia geográfica verificable entre estaciones y pistas; y series de apertura/cierre suficientemente completas. La disponibilidad pública de una página o mapa no garantiza que exista una API, un histórico descargable ni una licencia que permita reutilización automatizada.

La validación real exige observaciones nivológicas locales y registros temporales independientes de predicción/apertura. Sin ellos no puede medirse ni afirmarse la precisión del sistema frente a modelos meteorológicos o sistemas operativos de estación.

## Licencia

El código del proyecto se publica bajo MIT. Los nombres, datos, cartografía y contenidos de terceros mantienen sus derechos y condiciones de uso; su inclusión o transcripción no implica que estén licenciados bajo MIT.
