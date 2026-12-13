# NivoFormigal — NivoFusion-Pyrenees 0.4.0

Aplicación experimental para estimar la evolución física del manto y la continuidad potencial de las pistas de **Formigal y Panticosa**. Incluye API FastAPI, interfaz web, catálogo sectorial, simulación Monte Carlo y modo meteorológico demo/Open-Meteo.

> **Estado científico:** prototipo de investigación no validado. La probabilidad calculada no es una probabilidad calibrada de apertura ni una recomendación operativa. No utilizar para apertura/cierre, seguridad, rescate o gestión de explotación.

## Inicio rápido

Requisitos: Docker Engine y Docker Compose.

```bash
git clone https://github.com/DrRomanSalvador/NIEVE.git
cd NIEVE
cp .env.example .env
docker compose up --build
```

- Aplicación: http://localhost:8000
- API interactiva: http://localhost:8000/docs
- Estado: http://localhost:8000/api/health

Para detener: `docker compose down`. Para borrar también los datos persistidos de Postgres: `docker compose down -v`.

## Cambios de la versión 0.4.0\n\n### Endurecimiento del motor (Fase 1)\n\n- Validación estricta de las 336 entradas horarias: campos requeridos, tipos numéricos, valores finitos y no negatividad de precipitación/nevada/radiación. Los datos ausentes o corruptos ya no se convierten silenciosamente en cero.\n- Estado del manto separado en SWE de hielo y agua líquida retenida. La lluvia sobre nieve y el agua de fusión alimentan un reservorio líquido explícito; la recongelación transfiere masa a hielo y el exceso sobre la capacidad de retención drena.\n- Conservación de masa en la partición sólido/líquido, con la lluvia observada como límite inferior de la fase líquida y sin superar la precipitación total.\n- ROS se contabiliza sobre el manto presente durante la precipitación, incluso si la fusión de esa misma hora reduce después el hielo.\n- Se elimina el término simplificado de calor sensible de lluvia en la fusión, al no disponer de temperatura/energía de lluvia que lo sustente.\n- Cuantiles calculados con interpolación lineal y rechazo de ensembles vacíos/no finitos; semillas reproducibles y validación explícita del número de miembros.\n- Se añade salida separada para SWE total, SWE de hielo y agua líquida retenida.\n\nEl reservorio y el balance siguen siendo aproximaciones de una capa; esta mejora corrige la contabilidad interna, pero no convierte el modelo en un modelo físico multicapa ni valida sus parámetros.\n\n## Cambios heredados de la versión 0.3.0

### Motor NivoFusion-Pyrenees

- Unidades explícitas: SWE y flujos de agua en mm equivalentes de agua; espesor en cm; densidad relativa kg/L.
- Partición sólido/líquido acotada por la precipitación total cuando existe precipitación cuantificada; la lluvia observada limita la fracción sólida y evita sumar nieve y lluvia por encima del total.
- Conversión de nevada en cm a SWE mediante una densidad de nieve fresca asumida, marcada como aproximación.
- Balance horario simplificado: nieve nueva, fusión por grados-día, aporte de onda corta, retención de agua líquida, recongelación parametrizada y drenaje.
- ROS separado en lluvia que cae sobre un manto existente, acumulación de lluvia sobre nieve y probabilidad de superar un umbral heurístico.
- Continuidad física calculada como fracción de miembros Monte Carlo que cumplen simultáneamente umbrales heurísticos de SWE, espesor y daño ROS severo. No se interpreta el mero evento ROS como pérdida automática de esquiabilidad.
- Cuantiles P10/P50/P90 y 500 miembros por defecto (configurable).
- Error meteorológico de temperatura con componente temporal y crecimiento con el plazo.
- Cinco horizontes: 24 h, 48 h, 72 h, 7 días y 14 días.
- La API declara expresamente confianza baja/no validada y las fuentes dominantes de incertidumbre.

### Catálogo

Se ha sustituido la selección de 63 entradas por **147 nombres de pistas/itinerarios**, organizados según el desglose sectorial publicado por Aramón: Sextas–Tres Hombres (22), Izas–Sarrios (34), Anayet (29), Portalet (16), Sabocos (16) y Petrosos (30). Los nombres y dificultades proceden del parte público consultado.

Las cotas son bandas aproximadas de sector, no cotas topográficas de cada pista. No se asignan longitudes ficticias: la longitud queda sin dato. No hay trazados GPS ni geometrías reales integradas.

### API e interfaz

- Listado filtrable por estación, sector y nombre.
- Predicción por pista con cinco horizontes.
- P10–P90 para SWE y espesor.
- Probabilidad de continuidad física y probabilidad de evento ROS.
- Drenaje acumulado estimado.
- Estado operativo separado y explícitamente desconocido sin fuente oficial.
- Panel de alertas de cribado por ROS y baja continuidad.
- Reutilización de una única consulta meteorológica por estación en endpoints agregados, en vez de repetir una descarga por pista.

## Fuentes públicas

- [Parte de nieve oficial de Aramón](https://www.aramon.com/formigal-panticosa/partes/parteNieve): nombres, sectores y dificultad publicados.
- [Mapa y ficha técnica oficial](https://www.aramon.com/formigal-panticosa/conoce-la-estacion-formigal-panticosa.html?cat=38): información general del dominio y cartografía publicada.
- [Open-Meteo Forecast API](https://open-meteo.com/en/docs): meteorología horaria para el modo `open_meteo`.

La lista es una transcripción de nombres publicados en el parte consultado; la información operativa cambia y no se integra automáticamente. Open-Meteo es un proveedor de predicción, no un modelo meteorológico independiente. El conector utiliza una coordenada representativa por estación, no meteorología de alta resolución por trazado de pista. El modo demo es sintético y no constituye una previsión meteorológica.

## Endpoints

- `GET /api/health`
- `GET /api/stations`
- `GET /api/pistes?resort=formigal|panticosa`
- `GET /api/predictions/{piste_id}?mode=demo|open_meteo`
- `GET /api/predictions?resort=formigal|panticosa&mode=demo|open_meteo`
- `GET /api/alerts?resort=formigal|panticosa&mode=demo|open_meteo`

## Interpretación de las variables

- **SWE:** equivalente de agua del manto simulado; el estado inicial es un prior sintético, no una medición.
- **Espesor:** derivado de SWE y densidad simulada; no es una observación de profundidad.
- **Continuidad física:** frecuencia de miembros que superan umbrales heurísticos de SWE/espesor y no superan un umbral de ROS severo. No modela continuidad espacial real a lo largo de la geometría.
- **ROS:** probabilidad de superar un umbral acumulado heurístico de lluvia sobre nieve. No equivale a probabilidad de fusión completa, inestabilidad o cierre.
- **Apertura operativa:** no estimada. Se mantiene `unknown_no_official_feed`; no se infiere a partir de esquiabilidad física.
- **P10/P50/P90:** cuantiles de la distribución simulada; no son intervalos empíricos calibrados ni garantías de cobertura.

## Limitaciones técnicas restantes

1. **Estado inicial:** SWE/densidad parten de distribuciones sintéticas. No hay ingestión de espesores, SWE, perfiles o sensores nivometeorológicos locales.
2. **Modelo físico:** una capa simplificada. No resuelve estratigrafía, metamorfismo, asentamiento físico detallado, percolación y recongelación multicapa, balance energético completo, viento/transporte, avalanchas, drenaje topográfico ni interacción suelo-nieve.
3. **Fase de precipitación:** temperatura del aire como proxy de temperatura húmeda; no se integra humedad/perfil vertical. La densidad de nieve fresca es parametrizada.
4. **Fusión:** grados-día y onda corta simplificados; no sustituye un modelo energético de manto.
5. **ROS:** los umbrales de riesgo y daño son heurísticos y no están calibrados localmente.
6. **Continuidad:** los umbrales dependen de aproximaciones de cota/longitud; sin GPS no hay agregación longitudinal ni correlación espacial.
7. **Meteorología:** una coordenada por estación; no hay corrección orográfica por pista, downscaling ni combinación validada de ensembles independientes.
8. **Horizonte 7–14 días:** incertidumbre meteorológica y de estado elevada; 14 días es especialmente exploratorio.
9. **Apertura:** no existe integración de un feed oficial histórico/actual de apertura, remontes, trabajos de pistas o decisiones del operador.
10. **Calibración:** no hay backtesting temporal, calibración probabilística ni validación fuera de muestra. La etiqueta de confianza permanece baja/no validada.
11. **Cartografía:** no se ha construido mapa de pistas. El catálogo no contiene geometrías GPS; PostGIS está preparado en el esquema pero no participa todavía en la inferencia.
12. **Persistencia:** el esquema PostGIS existe, pero la API no escribe ni consulta ejecuciones/predicciones en la base de datos.

## Pruebas

```bash
cd backend
pip install -r requirements.txt
pytest -q
```

Las pruebas cubren alcance y recuento del catálogo, cinco horizontes, separación operativa, cuantiles, reproducibilidad, partición de precipitación, retención/drenaje, ROS y rechazo de datos meteorológicos inválidos. No equivalen a validación científica del modelo ni a un test de integración Docker completo.

## Siguiente trabajo necesario para una versión operativa

- Conseguir trazados y cotas de pista autorizados y verificables.
- Ingerir observaciones meteorológicas y nivológicas locales con control de calidad.
- Integrar inventario y estados oficiales de pistas/remontes con histórico.
- Construir un modelo de estado inicial mediante asimilación de observaciones.
- Sustituir los esquemas heurísticos por un modelo de energía/masa multicapa apropiado.
- Backtesting por estación, sector, altitud y pista; métricas Brier, reliability, CRPS y evaluación de eventos ROS.
- Calibración temporal fuera de muestra y monitorización de deriva.

## Licencia

MIT para el código del proyecto. Los datos, nombres, mapas y contenidos de terceros mantienen sus derechos y condiciones de uso.
