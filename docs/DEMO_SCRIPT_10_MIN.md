# Guion de demostración — 10 minutos

**Objetivo:** demostrar el flujo del producto, la trazabilidad y la representación honesta de límites. No presentar el modelo como predictor validado.

## Antes de compartir pantalla
- Abrir la aplicación y consultar /api/health. Registrar status, persistence.state, mode, schema_ready y last_checked_at. El estado waiting_for_postgis con last_checked_at nulo puede ser el estado inicial antes de la primera operación de persistencia; por sí solo no confirma fallo. No generar una petición de prueba contra producción: una petición normal de predicción puede persistir una captura real. Para una demo controlada, usar el entorno aislado Docker Compose con PostGIS y modo demo.
- Seleccionar Formigal y el modo de datos que vaya a demostrarse. Si se usa modo demo, decir explícitamente que es sintético.
- Actualizar el visor para obtener una captura reciente. No reutilizar un identificador histórico como si fuera el snapshot actual.
- Anotar en directo snapshot_id, snapshot_sha256, capture_id, ingested_at/fetched_at, snapshot_at y provenance_status.
- Si la persistencia no está disponible o el endpoint devuelve 503, detener la demostración de resultados y enseñar el estado de error. No cambiar a datos sintéticos sin anunciarlo.

## Minuto a minuto

### 0:00–1:00 — Alcance
Presentar NivoFusion como prototipo de exploración de escenarios y evaluación en modo sombra. Leer el aviso experimental de la interfaz.

### 1:00–2:00 — Estación y catálogo
Mostrar Formigal y Panticosa, catálogo y sectores. Aclarar que el catálogo no equivale a geometría GPS verificada por pista.

### 2:00–4:00 — Captura meteorológica actual
Actualizar el visor. Mostrar fuente, modo, estado de procedencia y los identificadores de la captura obtenida en ese momento. Distinguir hora de captura y hora de referencia del pronóstico. Si la fuente es sintética, indicarlo antes de interpretar cualquier resultado.

### 4:00–6:00 — Horizontes
Recorrer 24 h, 48 h, 72 h, 7 días y 14 días. Explicar que son cinco horizontes discretos, no una serie horaria por pista. Mostrar continuidad y ROS como indicadores modelados.

### 6:00–7:00 — Evidencia y ausencias
Mostrar el panel de procedencia, observación sectorial y mapa. Señalar explícitamente GPS no verificado, ausencia de DEM integrado y ausencia de calibración de campo cuando corresponda.

### 7:00–8:00 — Alertas y error
Mostrar el cribado de alertas y explicar que no son avisos operativos. Explicar el comportamiento HTTP 503: si falla la persistencia obligatoria, la simulación no se inicia.

### 8:00–9:00 — Piloto en modo sombra
Describir el ciclo de 4–8 semanas, datos que debe aportar la estación y comparación con observaciones independientes.

### 9:00–10:00 — Cierre
Acordar responsable de datos, variables, protocolo de calidad, ventana temporal y criterios de acuerdo. Repetir que no se utilizará para decisiones de seguridad.

## Registro de la demo
Completar durante la sesión, sin valores prefabricados:
- Fecha/hora UTC:
- Estación y modo:
- snapshot_id:
- snapshot_sha256:
- capture_id:
- ingested_at/fetched_at:
- snapshot_at:
- provenance_status:
- Estado de persistencia:
- Incidencias observadas:
