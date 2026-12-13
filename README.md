# NivoFormigal

Aplicación experimental de predicción probabilística pista por pista para Formigal y Panticosa. API FastAPI, interfaz web, PostGIS y modo demo.

> **Advertencia:** prototipo científico en desarrollo. No es un pronóstico oficial, no está calibrado ni validado con observaciones locales y no debe utilizarse para apertura, seguridad, rescate o decisiones de explotación.

## Inicio rápido

```bash
git clone https://github.com/DrRomanSalvador/NIEVE.git
cd NIEVE
cp .env.example .env
docker compose up --build
```

Interfaz: http://localhost:8000 · API: http://localhost:8000/docs · Health: http://localhost:8000/api/health

## Funcionalidad

- Catálogo inicial de más de 60 pistas con nombre, sector y dificultad; no es el inventario íntegro.
- Horizontes: 24 h, 48 h, 72 h, 7 días y 14 días.
- Monte Carlo reproducible, balance simplificado de SWE, precipitación sólida/líquida, fusión térmica, ROS y continuidad física.
- Cuantiles P10/P50/P90 de SWE y espesor de nieve.
- API de alertas de cribado por riesgo ROS y baja continuidad.
- Separación entre esquiabilidad física y apertura operativa: esta última queda desconocida sin feed oficial.
- Modo demo sintético y conector opcional Open-Meteo.
- Esquema PostgreSQL/PostGIS y pipeline de pruebas GitHub Actions.

## Estructura

```
.github/workflows/tests.yml
backend/app/{catalog,engine,main,weather}.py
backend/tests/test_engine.py
backend/Dockerfile
backend/requirements.txt
database/init.sql
frontend/{app.js,index.html,style.css}
docker-compose.yml
.env.example
```

## API

- `GET /api/health`
- `GET /api/stations`
- `GET /api/pistes?resort=formigal|panticosa`
- `GET /api/predictions/{piste_id}?mode=demo|open_meteo`
- `GET /api/predictions?resort=formigal|panticosa`
- `GET /api/alerts?resort=formigal|panticosa`

## Fuentes

- Parte oficial Formigal-Panticosa: https://www.aramon.com/formigal-panticosa/partes/parteNieve
- Ficha técnica y mapa oficial: https://www.aramon.com/formigal-panticosa/conoce-la-estacion-formigal-panticosa.html?cat=38
- Open-Meteo Forecast API: https://open-meteo.com/en/docs

El catálogo es una selección inicial basada en nombres/clasificaciones de partes públicos. No se ha integrado una API de inventario ni de apertura de Aramón. Open-Meteo es un proveedor, no un modelo meteorológico independiente. El conector consulta una coordenada representativa por estación, no una celda distinta por pista. No se afirma ingestión de datos internos, estaciones nivometeorológicas, webcams analizadas ni espesores medidos.

## Interpretación y límites

- **Continuidad física:** probabilidad modelizada de superar un umbral heurístico de espesor efectivo. No equivale a calidad de nieve ni aptitud oficial.
- **ROS:** índice heurístico de exposición acumulada a agua líquida; no modela estratigrafía, percolación/refreezing ni estabilidad.
- **Apertura operativa:** no estimada; se devuelve desconocida sin fuente oficial verificable.
- **14 días:** horizonte de incertidumbre muy alta.
- No hay mapa geográfico de pistas en esta versión: sin trazados GPS oficiales solo se ofrece el listado y el sector. Geometrías internas sintéticas por sector; no hay cálculo espacial por celdas.
- Cotas y longitudes aproximadas, no topografía validada.
- SWE inicial de prior sintético, no observación.
- Modelo de una capa simplificada: no resuelve estratigrafía, metamorfismo, asentamiento, viento/transporte, radiación completa, humedad del suelo o drenaje.
- Continuidad mediante umbrales heurísticos; sin correlación espacial calibrada.
- No hay backtesting, calibración probabilística ni validación fuera de muestra. P10/P50/P90 son cuantiles de simulación, no intervalos empíricamente calibrados.
- PostGIS está preparado mediante esquema; la API actual no persiste ni consulta predicciones.
- Alertas son umbrales de cribado, no avisos oficiales.
- Las pruebas están definidas, pero no se afirma que hayan pasado: no hay resultado CI verificado en esta entrega.

## Validación necesaria

Inventario oficial completo y geometrías; datos observados de temperatura, precipitación, viento, radiación y SWE; observaciones repetidas del manto; registros históricos de apertura/cierre; control de calidad; backtesting por pista/sector/altitud; calibración (Brier, reliability, CRPS); validación temporal fuera de muestra y auditoría independiente.

## Licencia

MIT provisional para el código. Los datos, cartografía y nombres de terceros conservan sus licencias y condiciones de uso.
