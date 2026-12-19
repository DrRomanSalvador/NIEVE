# Guion de demostración NIEVE (8–10 minutos)

## Preparación

- Identificar la versión por SHA y distinguir producción de rama experimental.
- No usar contenido Aramón copiado ni Open-Meteo Free.
- Si se muestran fixtures, rotularlos permanentemente como DEMO / SINTÉTICO.
- No simular una fuente live ni inventar timestamps.

## Secuencia

1. Mostrar selección de Formigal y Panticosa.
2. Abrir el panel de estado de fuentes y explicar que cada valor debe mostrar origen, timestamp, licencia y frescura.
3. Mostrar observación AEMET de estación diferenciada de predicción regional.
4. Explicar ECMWF AIFS como fuente meteorológica prevista; mostrar solo si la persistencia y el ciclo están efectivamente disponibles.
5. Mostrar CLMS únicamente si existe raster real descargado con QA; si no, mostrar estado «no disponible / catálogo identificado».
6. Mostrar histórico con distinción entre observación, reanálisis y producto modelado.
7. Generar CSV/PDF solo después de comprobar descarga y apertura en el entorno de demo.
8. Mostrar límites: sin ground truth independiente no hay validación de espesor ni ROS.
9. Cerrar con propuesta de piloto por hitos y prerrequisitos.

## Frases permitidas

- «Consolidación de fuentes con procedencia».
- «Forecast meteorológico de proveedor, no medición».
- «Cobertura satelital con QA, no espesor».
- «Predictor experimental no validado localmente».

## Frases prohibidas sin evidencia

- «Predice apertura».
- «Tiempo real» sin latencia medida.
- «Validado» o «calibrado» sin backtest independiente.
- «Cobertura completa» sin inventario autorizado.
- «Ahorra X horas/euros» sin medición.
