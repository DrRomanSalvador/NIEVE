# Guion de demostración — 10 minutos

**Objetivo:** enseñar el visor, la procedencia y los límites. No presentar el modelo como predictor validado ni como sistema operativo.

## Preparación
- Para una demo local desde un clon limpio: ejecutar ./scripts/demo.sh. El comando levanta Docker Compose, configura datos sintéticos y exige PERSISTENCE_AUTO_INIT=false; el esquema local se crea mediante el SQL de inicialización de Compose.
- Comprobar /health y /ready. Si /ready no devuelve 200, no presentar resultados calculados.
- Confirmar que el selector indica Demostración sintética. Los datos demo no son observaciones reales.
- No generar peticiones de prueba de predicción contra producción.
- Registrar en directo snapshot_id, snapshot_sha256, capture_id, fetched_at/ingested_at, snapshot_at y provenance_status.

## Minuto a minuto

### 0:00–1:00 — Alcance
Presentar NivoFusion como prototipo de exploración de escenarios y evaluación en modo sombra. Leer el aviso experimental.

### 1:00–2:00 — Estación y catálogo
Mostrar Formigal y Panticosa, catálogo y sectores. Aclarar que el catálogo no equivale a geometría GPS verificada por pista.

### 2:00–4:00 — Captura meteorológica
Mostrar fuente, modo, estado de procedencia e identificadores de la captura actual. Separar hora de captura y hora de referencia. Si la fuente es sintética, indicarlo antes de interpretar el resultado.

### 4:00–6:00 — Horizontes
Recorrer 24 h, 48 h, 72 h, 7 días y 14 días. Son horizontes discretos, no una serie horaria por pista. Continuidad y ROS son indicadores modelados.

### 6:00–7:00 — Evidencia y ausencias
Mostrar procedencia, observación sectorial y mapa. Señalar GPS no verificado, ausencia de DEM integrado y ausencia de calibración independiente cuando corresponda.

### 7:00–8:00 — Persistencia y errores
Mostrar /ready y el estado de persistencia. Si aparece el banner «Modo demostración: los resultados no se guardan», explicar que la simulación no se ejecuta y no hay resultados persistidos. Si la API devuelve HTTP 503, leer el detalle y detener la interpretación de resultados.

### 8:00–9:00 — Piloto en modo sombra
Explicar el ciclo de 4–8 semanas, los datos que debe aportar la estación y la comparación con observaciones independientes.

### 9:00–10:00 — Cierre
Acordar responsable de datos, variables, protocolo de calidad, periodo y criterios de aceptación.

## Plan B obligatorio

**Sin red externa, pero con Docker local disponible**
- Mantener la aplicación local y seleccionar Demostración sintética.
- Explicar que Open-Meteo no está disponible y que los datos son sintéticos.
- No describir el fallback como previsión observada ni como medición de estación.

**Sin persistencia o con /ready=503**
- Mostrar el banner fijo del visor.
- No intentar desactivar la protección ni forzar una simulación.
- Explicar que no se guardan resultados y que el endpoint rechaza la petición antes de simular.
- Si no puede levantarse el stack local, usar únicamente capturas E2E de CI identificadas como evidencia de fixture/demo, nunca como estado actual de la estación.

**Error HTTP 503**
- Mostrar el código y el detalle recibido.
- No repetir peticiones de forma masiva ni cambiar a modo sintético para ocultar el error.
- Registrar hora, endpoint y estado de /ready; reanudar solo cuando el servicio esté disponible.

## Registro de la demo
- Fecha/hora UTC:
- Estación y modo:
- Estado de /ready:
- snapshot_id:
- snapshot_sha256:
- capture_id:
- fetched_at/ingested_at:
- snapshot_at:
- provenance_status:
- Incidencias observadas:
