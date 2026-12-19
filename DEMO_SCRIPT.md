# NIEVE — Guion de demo de 10 minutos

**Regla:** identificar commit y entorno. Separar DEMO/SINTÉTICO de datos reales. No ocultar fuentes no disponibles.

1. (0:00–1:00) Mostrar versión, entorno y aviso de alcance. Seleccionar Formigal.
2. (1:00–2:00) Mostrar tarjetas de temperatura, precipitación, nieve y viento; cada valor con fuente y timestamp. Si no hay dato, mostrar null y motivo.
3. (2:00–3:00) Cambiar a Panticosa y comprobar que la estación y sus fuentes se identifican independientemente.
4. (3:00–4:30) Mostrar AIFS solo si hay ciclo real persistido: 60 pasos nominales de 6 h. No completar huecos ni interpolar.
5. (4:30–5:30) Mostrar AEMET: observación puntual y contraste hasta 48 h, sin confundirlo con predicción de pista.
6. (5:30–6:30) Mostrar CLMS como capa satelital; explicar resolución, fecha, QA y que no equivale a espesor.
7. (6:30–7:30) Mostrar histórico/reanálisis con etiqueta separada.
8. (7:30–8:30) Exportar CSV/PDF, abrirlos y revisar metadatos de procedencia.
9. (8:30–9:30) Mostrar health de fuentes: AVAILABLE, STALE, DEGRADED, UNAVAILABLE o NO_VERIFICABLE.
10. (9:30–10:00) Explicar validación pendiente, datos requeridos y alcance del piloto.

**No decir:** predictor validado, predice apertura, tiempo real sin latencia medida, cobertura completa, ahorro cuantificado, o datos Aramón integrados sin permiso.

Si AIFS, AEMET o CLMS no están disponibles en la demo, mostrar explícitamente su estado no disponible; nunca sustituirlos por datos sintéticos sin etiqueta.
