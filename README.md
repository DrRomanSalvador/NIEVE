# NivoFormigal · NivoFusion-Pyrenees 0.5.0

Prototipo experimental de simulación de evolución del manto nivoso y continuidad física potencial para las estaciones de **Formigal y Panticosa**. Incluye una API FastAPI, interfaz web, catálogo sectorial de 147 pistas/itinerarios, simulación Monte Carlo y meteorología de Open-Meteo o modo demo sintético.

> **Advertencia científica y operativa.** El sistema no está validado científicamente, no está calibrado con observaciones locales y no es una herramienta de apertura/cierre, seguridad, rescate ni gestión de explotación. Sus probabilidades son frecuencias de un ensemble de modelo, no probabilidades empíricas calibradas.

## Inicio rápido con Docker

Requisitos: Docker Engine y Docker Compose v2.

```bash
git clone https://github.com/DrRomanSalvador/NIEVE.git
cd NIEVE
cp .env.example .env
docker compose up --build
```

- Interfaz: http://localhost:8000
- Documentación interactiva de la API: http://localhost:8000/docs
- Salud y versión: http://localhost:8000/api/health
- Metadatos y limitaciones: http://localhost:8000/api/metadata
- Estado de conexión de fuentes: http://localhost:8000/api/sources

Para detener los contenedores: `docker compose down`. Para borrar también el volumen persistente de Postgres: `docker compose down -v`.

Modo por defecto: `demo`. Para usar la previsión de Open-Meteo, selecciona esa fuente en la interfaz o solicita `mode=open_meteo`. El modo demo genera forzamientos meteorológicos sintéticos; no es una previsión.

## Alcance del catálogo (Fase 2)

El catálogo contiene 147 entradas de Formigal y Panticosa, agrupadas en seis sectores:

| Estación | Sector | Entradas |
|---|---|---:|
| Formigal | Sextas–Tres Hombres | 22 |
| Formigal | Izas–Sarrios | 34 |
| Formigal | Anayet | 29 |
| Formigal | Portalet | 16 |
| Panticosa | Sabocos | 16 |
| Panticosa | Petrosos | 30 |
| **Total** | | **147** |

Los nombres y las dificultades se transcribieron del parte público de Aramón. La transcripción debe contrastarse con la publicación vigente del operador; no es un feed actualizado automáticamente.

**No se dispone de cotas verificadas individualmente, longitudes ni geometrías GPS de las pistas.** Los valores altitudinales heredados que el motor utiliza como proxies internos no se publican como metadatos de pista ni deben interpretarse como mediciones o cotas documentadas. La API devuelve las cotas, longitudes y geometrías como no disponibles.

Fuente de referencia del inventario: [parte de nieve de Aramón](https://www.aramon.com/formigal-panticosa/partes/parteNieve). La disponibilidad y las condiciones de reutilización de datos y cartografía deben verificarse con el titular.

## Modelo y resultados

Versión del motor: `0.5.0`.

El motor simula 336 pasos horarios y presenta cinco horizontes: 24 h, 48 h, 72 h, 7 días y 14 días. Usa un ensemble Monte Carlo (500 miembros por defecto, configurable hasta el límite del motor) y calcula P10/P50/P90.

El estado hídrico distingue SWE de hielo y agua líquida retenida. Incluye aportación de nieve y lluvia, fusión parametrizada, recongelación y drenaje por encima de una capacidad de retención heurística. El indicador ROS representa la frecuencia de miembros que superan un umbral acumulado heurístico de lluvia sobre nieve.

La **continuidad física** es la fracción de miembros que supera umbrales heurísticos de SWE y espesor y no rebasa un umbral de ROS severo. No evalúa la continuidad espacial real a lo largo de una pista: no hay geometría GPS ni perfil longitudinal.

La **apertura operativa** es independiente y permanece como desconocida (`unknown_no_official_feed`). No se deduce de la continuidad física ni se simula una decisión de Aramón.

Los cuantiles P10/P50/P90 describen la distribución interna del ensemble. No son intervalos de predicción calibrados, ni garantías de cobertura, ni medidas observadas.

## Transparencia y confianza (Fase 3)

La interfaz y la API distinguen:
- Continuidad física estimada por el modelo.
- Apertura operativa oficial, que no está conectada y por tanto es desconocida.
- Estado inicial sintético no observado.
- Confianza baja / no validada y fuentes de incertidumbre.
- Cotas, longitudes y geometrías no disponibles o no verificadas.

Las alertas son resultados de cribado del modelo, no alertas oficiales de la estación.

## Arquitectura de ingesta (Fase 4)

Se incorpora un contrato de observación normalizada en `backend/app/ingestion.py`. Cada registro contempla familia de fuente, identificador de registro, estación, variable, valor, unidad, tiempo de observación/vigencia/ingesta, indicador de calidad, condiciones/licencia y huella SHA-256 del payload. Los modelos rechazan campos no declarados, marcas temporales sin zona horaria y valores numéricos no finitos.

El contrato es una **base de arquitectura**, no una integración. La ruta `GET /api/sources` declara el estado real de cada fuente:

| Fuente | Estado en esta versión |
|---|---|
| Open-Meteo forecast | Integración meteorológica implementada |
| Aramón: apertura y remontes | No conectada |
| AEMET | No conectada |
| SAIH | No conectada |
| Histórico de apertura | No conectado |
| Observaciones locales de nieve/SWE | No conectadas |

No se ingieren datos de Aramón, AEMET o SAIH, ni se ha implementado persistencia de observaciones normalizadas. No se afirma que exista acceso, permiso de reutilización, API estable o histórico descargable para esas fuentes.

PostgreSQL/PostGIS está presente en Docker y existe un esquema SQL inicial, pero la API y el motor todavía no persisten ni consultan predicciones o geometrías en esa base de datos.

## API

- `GET /api/health`
- `GET /api/metadata`
- `GET /api/sources`
- `GET /api/stations`
- `GET /api/pistes?resort=formigal|panticosa`
- `GET /api/predictions/{piste_id}?mode=demo|open_meteo`
- `GET /api/predictions?resort=formigal|panticosa&mode=demo|open_meteo`
- `GET /api/alerts?resort=formigal|panticosa&mode=demo|open_meteo`

## Pruebas

```bash
cd backend
pip install -r requirements.txt
pytest -q
```

Las pruebas automatizadas cubren invariantes del motor, catálogo, cinco horizontes, separación entre estado físico y operativo, cuantiles, reproducibilidad, partición de precipitación, retención/drenaje, ROS, validación de entradas y contratos de observación. Los tests no constituyen validación nivológica de campo ni backtesting.

## Limitaciones científicas y técnicas conocidas

1. **Estado inicial sintético:** no se asimilan espesores, SWE, perfiles estratigráficos ni observaciones locales.
2. **Cotas internas no verificadas:** el motor conserva proxies altitudinales heredados. No son cotas oficiales por pista y afectan a la corrección térmica y a algunos umbrales heurísticos.
3. **Modelo de una capa:** no resuelve estratigrafía, metamorfismo, asentamiento detallado, percolación multicapa, balance energético completo, viento/transporte, avalanchas, drenaje topográfico ni acoplamiento suelo-nieve.
4. **Fase de precipitación:** utiliza temperatura del aire como proxy; no incorpora perfil vertical ni cálculo de temperatura húmeda.
5. **Fusión y densidad:** grados-día, radiación y densidad son parametrizaciones simplificadas, no mediciones.
6. **ROS y esquiabilidad:** umbrales heurísticos sin calibración local. No representan estabilidad del manto ni seguridad.
7. **Escala espacial:** una coordenada meteorológica representativa por estación; sin downscaling orográfico ni meteorología por trazado.
8. **Horizontes largos:** 7 y especialmente 14 días tienen incertidumbre elevada.
9. **Geometría:** sin trazados GPS, longitud ni perfil altitudinal por pista; no se calcula continuidad longitudinal real.
10. **Operación:** no hay feed actual o histórico de apertura, remontes, trabajos de pista ni decisiones del operador.
11. **Validación:** sin backtesting temporal, calibración probabilística, evaluación fuera de muestra ni comparación validada con ECMWF, GFS, ICON u otros modelos.
12. **Persistencia:** PostGIS está desplegado, pero aún no participa en el flujo de inferencia ni almacena ejecuciones.
13. **Ingesta externa:** salvo Open-Meteo, los conectores nombrados están pendientes; el contrato de observación no es un adaptador funcional.

## Qué aporta realmente 0.5.0

- Catálogo sectorial acotado a Formigal y Panticosa con 147 entradas y procedencia declarada para nombres/dificultades.
- Separación explícita de cotas documentadas frente a proxies internos no verificados.
- Interfaz y API más claras sobre confianza, límites y diferencia entre continuidad física y apertura operativa.
- Contrato tipado y validado para futuras observaciones con trazabilidad de fuente y calidad.
- Estado explícito de qué fuentes están implementadas y cuáles no.

Esta versión mejora la trazabilidad, la transparencia y la preparación técnica. **No aporta todavía una ventaja predictiva demostrada frente a los modelos meteorológicos ni una predicción de apertura de pistas.**

## Próximos hitos fuera de 0.5.0

- Obtener datos de pista con autorización y procedencia: cotas, trazados, longitudes y orientación.
- Conseguir series locales de nieve y meteorología con metadatos y control de calidad.
- Acordar acceso y condiciones de uso para estados actuales e históricos de pistas/remontes.
- Implementar adaptadores reales, persistencia y auditoría de datos.
- Asimilar observaciones para inicializar el manto y desarrollar/calibrar un modelo físico más completo.
- Ejecutar backtesting por estación/sector/altitud y evaluación temporal fuera de muestra (Brier, reliability, CRPS y eventos ROS).

## Licencia

El código del proyecto se publica bajo MIT. Los datos, nombres, mapas y contenidos de terceros mantienen sus derechos y condiciones de uso.
