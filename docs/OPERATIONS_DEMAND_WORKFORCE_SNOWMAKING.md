# NieveOps — previsión de demanda, dimensionamiento de personal y producción de nieve

**Propuesta de producto para estaciones de montaña.** NIEVE evoluciona hacia una plataforma de planificación operativa que traduce escenarios meteorológicos/nivológicos y señales de demanda en decisiones cuantificadas de personal, turnos y producción de nieve. Este documento define el diseño y los contratos; no afirma que las integraciones privadas ni el optimizador estén desplegados.

## 1. Decisión que resuelve

Para cada estación, zona operativa, actividad y semana (con granularidad diaria/turno cuando los datos lo permitan), responder:
- ¿Cuántos visitantes/esquiadores esperamos y con qué intervalo de incertidumbre?
- ¿Qué capacidad estará realmente disponible según nieve, pistas/remontes abiertos, viento, accesos y calendario?
- ¿Cuántas personas necesitamos por función, zona, turno y cualificación?
- ¿Qué turnos conviene activar, ampliar, reducir o mantener como reserva?
- ¿Cuál es el coste esperado y el riesgo de infra/sobredimensionamiento?
- ¿Qué ventanas son técnicamente adecuadas para producir nieve y qué restricciones de agua, energía, temperatura húmeda y capacidad limitan la producción?

La salida es recomendación de planificación, no asignación automática de personas ni decisión de seguridad.

## 2. Arquitectura funcional

### A. Forecast de demanda

Objetivos separados:
1. Afluencia total diaria/semanal.
2. Distribución horaria y por zona.
3. Demanda por servicio: remontes, escuela, alquiler, restauración, aparcamiento y atención.
4. Escenarios bajo/central/alto y distribución probabilística.

Features candidatas:
- Históricos de forfaits vendidos/escaneados, entradas por torno, reservas, ocupación, parking, alquiler, restauración agregada y afluencia por lift/zona.
- Calendario escolar y festivos por mercado emisor, día de semana, vacaciones, eventos, precios/promociones y reservas anticipadas.
- Previsión meteorológica por cota y zona: temperatura, precipitación/fase, viento, visibilidad, radiación, lluvia y alertas.
- Estado observado/previsto de nieve y capacidad esquiable: cobertura, espesor/SWE solo donde haya referencia válida, pistas/remontes previstos, cierres y calidad de nieve.
- Históricos de apertura, incidencias, colas, capacidad de transporte y condiciones de acceso.

Modelos: baseline estacional y calendario; regresión Poisson/NegBin para conteos; GAM/GBDT para no linealidad; modelos jerárquicos para compartir señal entre zonas sin borrar diferencias; quantile regression/conformal solo con calibración comprobada. Validación temporal por temporada y semana, con backtest rolling-origin. Modelos de afluencia deben distinguir demanda latente de capacidad limitada: ventas/entradas observadas bajo cierre no equivalen a demanda potencial sin censura.

### B. Traducción demanda → carga de trabajo

Construir una matriz versionada de estándares operativos por actividad y zona:
- Unidad de carga (visitantes/hora, esquiadores/turno, comidas/hora, equipos alquilados/día).
- Productividad observada por FTE/turno y curva de servicio.
- Mínimos de seguridad/operación definidos por Aramón, cualificaciones, polivalencia autorizada y cobertura mínima.
- Tiempos de apertura/cierre, preparación, limpieza, pausas, solapes y traslados entre zonas.
- Restricciones contractuales y laborales aplicables: jornada, descanso, convenio, disponibilidad, horas máximas, calendario y cualificaciones.

No inventar ratios de plantilla. Se aprenden de datos históricos y se aprueban por responsables de cada área. Los mínimos de seguridad y dotaciones reglamentarias son restricciones duras, nunca variables de optimización económica.

### C. Optimizador de turnos y activación

Variables de decisión:
- trabajadores por rol/zona/turno;
- activación y fecha de llamada de personal temporal;
- horas ordinarias/complementarias/extraordinarias solo si son legales y permitidas;
- reserva de capacidad y pool polivalente;
- turnos y asignaciones factibles respetando disponibilidad y cualificación.

Función objetivo multiobjetivo:
minimizar coste laboral + coste esperado de déficit de servicio + coste de exceso de capacidad + penalización por cambios tardíos de turnos. Los pesos y niveles de servicio los decide el cliente; el modelo informa la frontera coste-servicio y sensibilidad.

Restricciones duras: legislación y convenio, descansos, jornada, cualificaciones, dotaciones mínimas, contratos, disponibilidad, cobertura horaria, aforo/capacidad de instalaciones y restricciones de seguridad. No se recomienda una asignación individual sin datos de RRHH autorizados y revisión humana.

Salida: plantilla recomendada por función/zona/día/turno; rango bajo/central/alto; coste de personal; puestos críticos; déficit/superávit; turnos a activar y fecha límite de decisión; sensibilidad a escenarios meteorológicos y demanda. Explicar cada recomendación y sus datos de entrada.

### D. Producción de nieve

Módulo separado de workforce:
- Predicción de ventanas de producción con temperatura húmeda, temperatura, humedad, viento, precipitación, radiación y forecast por cota.
- Inventario de capacidad: cañones, curvas de producción por wet-bulb, bombeo, balsas, tuberías, energía, caudal, restricciones y mantenimiento.
- Restricciones de agua, energía, permisos, límites ambientales, prioridades de pistas y presupuesto.
- Estimación de volumen producido solo con curvas y telemetría verificadas; no derivar producción de un índice meteorológico.
- Optimización de ventanas y asignación por sector con incertidumbre y coste marginal.

Nunca emitir orden automática de encendido ni exceder límites de agua/energía/permiso. El plan se somete a aprobación del responsable de nieve.

### E. Control de gestión y aprendizaje

- Comparar forecast vs real por semana, zona, servicio y rol.
- Registrar decisión humana, versión de recomendación, override y motivo.
- Medir coste de infra/sobredimensionamiento, horas sin cubrir, colas/esperas, productividad, servicio, cambios tardíos y producción de nieve vs plan.
- Reentrenar solo tras control de calidad y aprobación; mantener backtests reproducibles y monitorización de drift.

## 3. Datos requeridos de Aramón

### Imprescindibles para un primer modelo de demanda
- 3–5 temporadas históricas, idealmente más, de forfaits/entradas por día y franja horaria; ventas anticipadas y reservas con fecha de compra.
- Identificador de estación/zona/lift/servicio y calendario de aperturas/cierres/capacidad.
- Calendario de festivos/vacaciones, eventos, promociones y precios.
- Meteorología histórica y forecasts archivados por ciclo (no solo el último forecast observado).
- Registro de cierres, incidencias, colas y accesos para modelar demanda censurada.

### Imprescindibles para dimensionar plantilla
- Plantillas reales por rol, zona, turno y fecha; horas planificadas y realizadas; costes cargados por categoría.
- Productividad por actividad y medidas de servicio.
- Cualificaciones, disponibilidad y restricciones contractuales en forma minimizada/seudonimizada.
- Mínimos operativos y de seguridad aprobados por responsables.

### Imprescindibles para nieve producida
- Telemetría por cañón/sector: inicio/fin, caudal, presión, wet-bulb, volumen, agua y energía.
- Capacidad de balsas/bombeo, límites de captación/vertido, permisos y restricciones ambientales.
- Costes horarios y curvas reales de producción por equipo.

Los datos personales de trabajadores no son necesarios para el forecast agregado. Para optimización de turnos, utilizar identificadores seudónimos y acceso mínimo, con revisión RGPD y laboral. Sin estos datos privados, el sistema solo puede ofrecer escenarios hipotéticos; no puede afirmar ahorros reales ni una plantilla óptima específica de Aramón.

## 4. MVP operativo por etapas

**MVP A — planificación semanal asistida (primer producto que debe venderse):**
- Forecast de afluencia semanal por estación/zona con intervalos y explicación.
- Escenarios de nieve/meteorología y capacidad prevista.
- Conversión a demanda de carga de trabajo mediante ratios introducidos y aprobados por Aramón.
- Plan de plantilla por función/turno y coste estimado; comparador contra plan humano actual.
- Simulador what-if: temporada cálida, nevada, viento/cierre, puente/festivo, demanda alta/baja.
- Exportación Excel/CSV/PDF, auditoría de supuestos y overrides.
- Modo sombra durante al menos una ventana operativa: no asigna personal, compara recomendación con decisión real.

**MVP B — optimización integrada:** restricciones de convenio/contrato, disponibilidad, cualificaciones, integración RRHH y optimización matemática de turnos.

**MVP C — nieve producida:** predicción de ventanas, optimización sectorial y coste agua/energía, tras integrar telemetría y límites autorizados.

## 5. Métricas de aceptación

Demanda: WAPE/MAE/RMSE por horizonte, sesgo, pinball loss por cuantiles, cobertura de intervalos y skill vs baseline estacional. WAPE no se reporta cuando el denominador es cero; se reporta MAE y distribución.

Plantilla: error de FTE/horas por rol/turno; porcentaje de turnos cubiertos; déficit/exceso; coste planificado vs real; cambios tardíos; servicio/colas. Evaluar coste total y restricciones, no solo precisión de demanda.

Nieve producida: error de volumen por sector/ventana, agua/energía por m³, cumplimiento de límites y disponibilidad de pista; solo si hay telemetría de referencia.

Validación: rolling-origin temporal, holdout de temporada y holdout por estación/zona; evitar leakage por ventas anticipadas, cierres y forecasts revisados. Comparar contra planificación humana y baseline estacional. Publicar intervalos, N, missingness, cobertura y límites.

## 6. Seguridad, gobierno y límites

- No automatizar contratación, despido, evaluación individual ni asignación laboral sin gobernanza, consulta laboral y evaluación jurídica.
- No usar datos personales para predecir rendimiento individual.
- Las restricciones de seguridad y legales son hard constraints.
- Los pronósticos no sustituyen decisiones de dirección de estación, RRHH, explotación ni responsable de nieve.
- Cada dato privado requiere autorización, finalidad, retención, control de acceso y trazabilidad.
- Los escenarios no se presentan como ahorro realizado hasta compararlos con costes reales y un diseño de evaluación acordado.

## 7. Definition of Done

1. Contratos y validadores para datasets agregados de demanda, turnos, capacidad, nieve y costes.
2. Dataset de entrenamiento trazable y con licencias/autorizaciones.
3. Forecast baseline y modelo probabilístico con backtest temporal/espacial.
4. Conversión demanda-carga mediante estándares aprobados por cada área.
5. Optimizador factible con restricciones laborales y de seguridad testeadas.
6. Simulador y explicabilidad de escenarios; exportaciones y registro de decisiones.
7. Shadow run contra plan real, métricas y evaluación de coste-servicio.
8. Módulo de nieve producida con telemetría y límites verificados.
9. Seguridad, RGPD, auditoría, roles y aprobación humana.

## 8. Capacidades backend implementadas en la rama de producto

La rama incorpora una primera API stateless de planificación y tres herramientas de control de datos/validación. Su disponibilidad en producción depende de merge, CI y despliegue; una rama abierta no equivale a servicio operativo.

- `POST /api/v1/operations/workforce/plan`: baseline empírico aislado por estación, zona y actividad, usando solo observaciones anteriores del mismo día de semana; escenarios explícitos; conversión a dotación y coste con estándares introducidos por el cliente; abstención si faltan muestras o estándares. `resort` es obligatorio (`formigal` o `panticosa`) en históricos, periodos y estándares.
- `POST /api/v1/operations/workforce/import/csv/preview`: valida CSV UTF-8 con esquema explícito (fecha, estación, zona, actividad, visitantes y estado de apertura; capacidad opcional), límite de 5 MiB/20.000 filas, rechazo de archivo completo ante errores y detección de duplicados por estación/zona/actividad/fecha. No persiste los datos.
- `POST /api/v1/operations/workforce/data-quality`: perfil estructural de fechas, grupos separados por estación, duplicados, cierres y observaciones censuradas por capacidad. No corrige ni elimina registros automáticamente.
- `POST /api/v1/operations/workforce/backtest`: rechaza claves de negocio duplicadas (estación/fecha/zona/actividad) en lugar de contar observaciones repetidas como muestras independientes; después ejecuta un backtest temporal expanding-window del baseline, usando exclusivamente fechas anteriores a cada observación evaluada y con límite de 5.000 filas por ejecución. Informa MAE, sesgo, WAPE y cobertura empírica P10–P90.
- `GET /api/v1/operations/workforce/health`: declara método y capacidades presentes.


### Contrato mínimo de planificación

La estación se especifica en cada observación, periodo y estándar; no se infiere a partir de la zona ni se aplica una estación por defecto. Los valores admitidos son exclusivamente `formigal` y `panticosa`.

El CSV debe incluir la cabecera exacta:

```csv
day,resort,zone,activity,visitors,open,capacity
```

Ejemplo de registro:

```csv
2026-12-01,formigal,Anayet,rental,120,true,300
```


El backtest es descriptivo y evalúa únicamente el baseline histórico. No acredita sensibilidad meteorológica, causalidad, calibración probabilística ni rendimiento futuro. El umbral de censura del 98% es una regla provisional que debe validarse con Aramón y con la semántica real de capacidad. La API aún no incorpora carga CSV/XLSX, almacenamiento multiusuario, forecast entrenado, integración meteorológica/nival en el estimador, ni optimización matemática de turnos. No debe utilizarse para asignar personal sin validación y aprobación del cliente.


## 9. Dirección por estación: contrato de salida

La respuesta de planificación separa explícitamente Formigal y Panticosa. Además del detalle por día/zona/actividad, expone:
- `coverage_by_resort`: periodos evaluados, recomendaciones disponibles y periodos sin recomendación por estación.
- `sum_of_period_cost_quantiles_by_resort_eur`: suma aritmética de las estimaciones P50/P90 de coste de cada periodo válido, separada por estación. No es un cuantil de coste de cartera/temporada ni modela dependencia entre periodos.
- `aggregate_cost_eur`: suma combinada de las estimaciones de coste por periodo de ambas estaciones. Sus P50/P90 son sumas de cuantiles por periodo, no cuantiles conjuntos; no deben interpretarse como distribución de coste total ni presupuesto aprobado.

La ausencia de históricos suficientes o de estándares aprobados produce abstención para el periodo afectado. Un resultado disponible es un baseline empírico de escenario, no una previsión validada ni una orden de plantilla. El responsable debe poder revisar los datos, estándares, supuestos, periodos sin cobertura y costes de cada estación por separado antes de aprobar cualquier decisión.


## 10. Contexto turístico externo IAEST

Se expone `GET /api/v1/operations/tourism-context` con autenticación de operaciones. El endpoint devuelve un snapshot de marzo de 2026 del Pirineo aragonés; IAEST ya publica el boletín de octubre de 2026 (15/12/2026), pero ese detalle aún no está importado, con viajeros, pernoctaciones, ocupación de plazas, estancia media y empleo en hoteles, turismo rural, apartamentos y campings.

Este contexto territorial es mensual y agregado. No representa afluencia de esquiadores, forfaits, visitas diarias, demanda por estación ni ocupación de pistas de Formigal o Panticosa. No entra en el cálculo de plantilla ni sustituye históricos de estación. La reutilización se rige por las condiciones generales publicadas por IAEST: no alterar el contenido ni su sentido, citar la fuente y la fecha de actualización, y no sugerir patrocinio de IAEST.


### External weather context
The authenticated `GET /api/v1/operations/forecast-context` endpoint returns the attributed Nevasport / La Meteo por Joseba forecast for 19–23 December 2026. Its snow accumulation figures are forecasts, not observations, and are excluded from operational alerts, snowmaking, opening decisions and workforce calculations. The published JSON endpoint has been identified as `https://formigal-weather.onrender.com/published.json`. The authenticated forecast endpoint fetches it on demand, validates the feed and refuses stale data. Direct retrieval has not yet been verified by an executed request. The portal's Open-Meteo API plan and commercial redistribution authority remain unknown.


### Formigal Weather snapshot
The authenticated `GET /api/v1/operations/formigal-weather-snapshot` endpoint fetches the published JSON feed on every request and rejects malformed or older-than-six-hour editions with HTTP 503. The expired local snapshot was removed; there is no stale fallback. This is request-time retrieval, not a background scheduler. It remains context only, not a measured snow depth, operational observation, official piste status or staffing input. Model disagreement is a spread, not a probability.
