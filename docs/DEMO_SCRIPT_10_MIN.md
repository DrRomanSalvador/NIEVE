# Guion de demostración — NIEVE

**Objetivo:** enseñar el visor de Formigal, la procedencia y los límites del MVP. No presentar el modelo como predictor validado ni como sistema operativo.

## Preparación

- Comprobar `/health` y `/ready`. Si `/ready` no devuelve HTTP 200, no presentar resultados calculados.
- Confirmar que el modo inicial aparece como sintético. Solo mostrar Open-Meteo cuando la interfaz indique que el plan comercial, la clave y el endpoint están configurados; identificarlo siempre como previsión, no observación.
- Leer el aviso experimental y comprobar el SHA de build en el pie de página. Si aparece «no verificado», no atribuir la sesión a una revisión concreta.
- No usar datos sintéticos como observaciones de estación.

## Recorrido

### 0:00–1:00 — Alcance

Presentar NIEVE como MVP experimental de evaluación en modo sombra, limitado a Formigal.

### 1:00–2:00 — Catálogo

Mostrar los sectores y los filtros. Aclarar que los nombres y la dificultad proceden de una transcripción del parte público y que el catálogo no acredita completitud, cotas, longitudes ni apertura.

### 2:00–4:00 — Captura meteorológica

Mostrar fuente, estado de procedencia, hora de captura y primer instante del pronóstico. Separar previsión de observación sectorial.

### 4:00–6:00 — Horizontes

Recorrer 24 h, 48 h, 72 h, 7 días y 14 días. Son horizontes discretos. Continuidad y ROS son indicadores modelados.

### 6:00–7:00 — Esquema y datos ausentes

Mostrar el esquema de sectores. Indicar que no representa posiciones reales ni geometrías GPS. Mostrar los campos ausentes y no verificados.

### 7:00–8:00 — Persistencia y errores

Mostrar `/ready` y el estado de persistencia. Si aparece HTTP 503, detener la interpretación de resultados y explicar que la persistencia no está disponible.

### 8:00–9:00 — Piloto en modo sombra

Explicar el ciclo propuesto de 4–8 semanas y los datos fechados que debe aportar la estación.

### 9:00–10:00 — Cierre

Acordar responsable de datos, variables, protocolo de calidad, calendario y criterios de aceptación.

## Plan B

**Sin red externa:** no presentar previsión como actual. Mostrar únicamente la interfaz y las capturas E2E identificadas como fixtures.

**Sin persistencia o con `/ready=503`:** no forzar simulaciones ni desactivar protecciones. Registrar hora, endpoint y estado; detener la interpretación de resultados.

**Sin geometría:** mostrar el aviso de ausencia; no sustituirla por líneas o puntos sintéticos.
