# ADR-S9I-001 — Declaración de cobertura Formigal y Panticosa

- Estado: ACCEPTED_FOR_UI_DISCLOSURE / BLOCKED_OWNER_FOR_CATALOGUE_CHANGES
- Fecha: 2026-12-14
- Subtarea: S9i / D5
- Rama: `feat/s9i-formigal-panticosa-coverage`
- Catálogo protegido: `backend/app/catalog.py` (sin cambios)

## Decisión

La interfaz declara los registros que recibe del catálogo por estación y sector, pero no los presenta como inventario completo ni como cobertura operativa. Panticosa figura como incluida cuando existen registros en el catálogo. No se añaden ni eliminan pistas del catálogo protegido en esta subtarea.

## Recuento reproducible del catálogo fuente

El `RAW` de `backend/app/catalog.py` contiene 147 registros nominales:

| Estación | Sectores presentes | Registros |
|---|---:|---:|
| Formigal | 4 | 101 |
| Panticosa | 2 | 46 |
| Total | 6 | 147 |

Formigal: Tres Hombres–Sextas (22), Izas–Sarrios (34), Anayet (29), Portalet (16).
Panticosa: Sabocos (16), Petrosos (30).

Por tanto, 147 = 101 + 46. El número 101 es el subtotal de Formigal; 46 es el subtotal de Panticosa. Estos son recuentos de filas del catálogo, no una auditoría independiente del número de pistas actualmente reconocidas por el operador.

## Discrepancia 147 / 101 / 222

- 147: recuento de filas nominales del catálogo.
- 101: subtotal de filas asignadas a Formigal.
- 222: AUSENTE / NO VERIFICADO. No se encontró una fuente, definición de unidad, consulta o artefacto reproducible que permita asociar este valor a pistas, sectores, alertas o cualquier otra magnitud.
- El informe S9a `docs/reports/S9A_DISTRIBUTION_COMPARISON.md` declara expresamente que no existe baseline ni dataset no productivo versionado. No aporta explicación estadística de 147/101/222 ni permite concluir saturación.

No se atribuye el valor 222 por inferencia. Para resolverlo, el propietario debe aportar el informe/artefacto original con definición de la métrica, fecha, filtros, universo y fuente.

## Faltantes comprobables y alcance de la lista

No existe en la evidencia revisada un inventario maestro oficial, fechado y completo con el que comparar los nombres del catálogo. En consecuencia, no es posible enumerar honestamente nombres de pistas que estén ausentes: una lista de nombres inventada o deducida de una fuente parcial sería engañosa.

Sí constan estos faltantes de evidencia para el conjunto de registros:

1. Cotejo de integridad contra inventario oficial vigente de Formigal y Panticosa: AUSENTE / NO VERIFICADO.
2. Geometría GPS individual, vinculada inequívocamente a cada ID: no disponible en el catálogo fuente; cualquier geometría comunitaria requiere correspondencia y validación separada.
3. Cotas superior/inferior individuales medidas o derivadas de DEM con CRS, datum vertical, producto, fecha y control de calidad: las cifras heredadas del catálogo son proxies internos no verificados.
4. Longitud individual de pista con método y fuente trazables: no disponible en el catálogo fuente.
5. Fuente oficial de estado de apertura/cierre por pista y fecha efectiva: no conectada. La presencia en el catálogo no implica que esté abierta.
6. Fuente y fecha de cada alta, baja, cambio de nombre, sector o dificultad: la atribución actual es transcripción del parte público de Aramón; no constituye un registro histórico completo.

La interfaz cuenta dinámicamente los estados de geometría, cota y longitud que devuelve `GET /api/pistes`; si no puede leer el endpoint, declara cobertura no verificable. Los recuentos son de registros recibidos, no de pistas operativas.

## Propuesta sometida al propietario — BLOCKED_OWNER

Solicitar al operador/propietario del catálogo un export versionado y fechado que contenga:
- identificador estable y nombre oficial de cada pista;
- estación, sector y dificultad vigente;
- estado operativo y fecha/hora de validez, si se pretende mostrar apertura/cierre;
- geometría oficial o autorización para usar una fuente cartográfica externa;
- perfil altimétrico, longitud, CRS, datum vertical, método y precisión;
- fuente, licencia, atribución y fecha de actualización.

Después, generar un diff reproducible por estación/sector/ID y someter cada alta, baja o corrección a revisión del propietario. Solo entonces podrá proponerse un cambio en el archivo protegido. No se autoriza ni ejecuta aquí ninguna modificación del catálogo.

## Criterio de aceptación D5

- La UI muestra estación, número de sectores y número de registros recibidos para ambas estaciones.
- La UI declara explícitamente si Panticosa está incluida.
- La UI lista los faltantes de integridad y metadatos conocidos.
- Nunca afirma cobertura completa ni equipara inclusión en catálogo con apertura.
- El catálogo protegido permanece sin cambios.
- La integridad contra inventario oficial queda `BLOCKED_OWNER` hasta recibir fuente maestra.

## Evidencia y límites

- Fuente de nombres/dificultad declarada en el docstring y metadatos del catálogo: parte público de Aramón.
- Recuento derivado de `RAW` y de las agrupaciones de sectores del mismo archivo.
- S9a: `AUSENTE / NO VERIFICADO`; baseline, distribución posterior y saturación no determinados.
- No se ha consultado ni escrito PostgreSQL de producción para esta decisión.
- No se ha verificado un inventario maestro externo completo en esta subtarea.
