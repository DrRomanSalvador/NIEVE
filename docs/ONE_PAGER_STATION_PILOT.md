# NivoFusion-Pyrenees — ficha de piloto para estaciones

**Posicionamiento:** prototipo de exploración de escenarios y evaluación en modo sombra para estaciones.

## Qué problema aborda
Las previsiones, los partes de nieve, la geometría de pistas y las observaciones operativas pueden tener escalas, frecuencias y procedencias diferentes. Revisar escenarios exige saber qué dato se utilizó, cuándo se capturó y qué falta.

## Qué hace hoy
- Consulta previsiones meteorológicas horarias y conserva identidad de contenido y metadatos de captura.
- Calcula escenarios mediante un ensemble Monte Carlo para horizontes discretos de 24 h, 48 h, 72 h, 7 días y 14 días.
- Presenta indicadores modelados de continuidad física y cribado de lluvia sobre nieve (ROS).
- Permite inspeccionar catálogo sectorial, procedencia y estado de disponibilidad de datos.
- Distingue previsión, captura, observación sectorial disponible y datos ausentes/no verificados.

## Qué no hace
No es un predictor validado de apertura, transitabilidad o seguridad. No sustituye al equipo de pistas, partes oficiales, meteorólogos ni nivólogos. No calcula ni certifica estabilidad del manto o peligro de aludes. La salida actual no está calibrada contra una serie independiente de observaciones pista a pista.

## Trazabilidad meteorológica
Cada captura meteorológica se identifica por el SHA-256 del contenido canónico y por un identificador de captura distinto. La interfaz separa la hora de captura registrada de la hora de referencia del pronóstico. Los datos sintéticos se etiquetan como tales. La transacción de snapshots ha superado pruebas CI contra PostgreSQL 16 aislado para inserción de 336 filas, rollback, concurrencia con dos conexiones e idempotencia de filas horarias. El test no aplica el esquema PostGIS completo ni valida la base de producción.

## Piloto propuesto: 4–8 semanas
1. Semana 1 — preparación: acordar pistas, variables, fuentes, permisos, unidades, sincronización horaria y protocolo de calidad.
2. Semanas 2–3 — ingesta y modo sombra: incorporar geometrías y observaciones de estación; ejecutar sin influir en decisiones operativas.
3. Semanas 3–6 — comparación: asociar cada salida con observaciones independientes posteriores y registrar discrepancias, faltantes y cambios de fuente.
4. Semanas 7–8 — evaluación y decisión: revisar resultados, limitaciones y coste de mantenimiento; decidir si procede una fase adicional.

**Estado del despliegue:** el smoke test read-only devuelve HTTP 200 en /api/health; persistence.state figura degraded/waiting_for_postgis con schema_ready=false y last_checked_at=null. Es el estado previo al primer intento de inicialización y no prueba ausencia de PostGIS. La disponibilidad real de la persistencia en Railway permanece no verificada. El E2E local con Docker Compose y PostGIS sí está aprobado.

El calendario se ajusta al volumen y calidad de datos aportados.

## Entregables
- Inventario de fuentes, licencias, unidades y calidad.
- Registro reproducible de capturas y versiones del modelo.
- Informe de cobertura y faltantes de datos.
- Comparación temporal entre indicadores del modelo y observaciones de la estación.
- Informe de discrepancias y análisis por sector/horizonte.
- Recomendación documentada de continuar, corregir o detener.

## Criterios de éxito medibles
Los umbrales se acuerdan y registran antes de analizar resultados. Se medirán:
- porcentaje de observaciones de estación que pueden emparejarse con una salida válida dentro de una ventana temporal definida;
- completitud de datos por variable, pista, sector y día;
- acuerdo entre categorías o rangos modelados y observados, usando métricas elegidas con la estación y mostrando incertidumbre;
- error absoluto y sesgo de variables continuas cuando ambas fuentes midan la misma magnitud y unidad;
- estabilidad de resultados ante datos faltantes y cambios de fuente;
- proporción de salidas correctamente marcadas como degradadas/no disponibles.

No se promete una cifra de precisión ni superioridad previa. La aceptación depende de los datos reales y del protocolo acordado.

## Requisitos para comenzar
La estación debe facilitar geometrías autorizadas, observaciones fechadas con unidades y método, y registros operativos históricos suficientes para evaluar el acuerdo. Sin datos independientes, el piloto solo puede evaluar funcionamiento técnico y trazabilidad, no validez científica.
