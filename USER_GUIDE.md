# Manual de usuario — NIEVE (estado actual y piloto)

## 1. Propósito y aviso

NIEVE es un prototipo de análisis y trazabilidad de información meteorológica/nival. En el piloto se utilizará en modo sombra para comparar datos y métodos. **Modelo experimental; no sustituye avisos oficiales ni decisiones de seguridad.**

No usar la interfaz para abrir/cerrar pistas, gestionar remontes, autorizar actividades, evaluar peligro de aludes, rescate ni ninguna decisión de seguridad.

## 2. Estado de disponibilidad

La versión pública desplegada es una release de demostración/evaluación. No equivale al entorno de piloto configurado. No se ha confirmado que el dashboard actual incluya onboarding por cliente, carga histórica, roles admin/técnico/lector, exportación de incidencias o historial de cambios. Estas capacidades solo se describirán como disponibles cuando una versión de release las implemente y supere pruebas.

Los datos ausentes se deben mostrar como **“sin datos”**, nunca como “sin nieve”. Los registros sintéticos, si se habilitan para pruebas de interfaz, deben quedar aislados y rotulados SIMULATED_NOT_OBSERVED; no se mezclan con resultados del piloto.

## 3. Flujo de evaluación propuesto

1. El responsable técnico confirma la estación y temporada incluidas en el acuerdo.
2. El responsable de datos entrega ficheros y manifiestos autorizados por canal acordado.
3. El proveedor valida formato, encoding, unidades, timestamps, zona horaria, rangos, QC, huecos, duplicados y CRS.
4. El cliente revisa el informe de calidad y confirma el significado de cada variable.
5. Se congela el protocolo de evaluación, los baselines y el holdout.
6. Se consulta el dashboard y se compara con observaciones independientes; cada salida debe mostrar fuente, fecha de emisión, hora válida, unidad, soporte y estado de calidad.
7. Se exportan los resultados aceptados y se revisan las limitaciones en el informe final.

## 4. Procedencia

Distinguir siempre: observación medida, previsión numérica, producto de reanálisis, producto satelital derivado, salida modelada y escenario sintético. No tratar FSC/NDSI o clases de nieve satelital como profundidad de nieve. No convertir valores de sector o estación en medidas por pista.

## 5. Estados

- OBSERVED: observación con fuente, timestamp, unidad y QC trazables.
- FORECAST: previsión con proveedor, modelo, ciclo, lead y hora válida.
- MODELLED: estimación derivada por el modelo; no es medición.
- SYNTHETIC: fixture/escenario; solo sandbox.
- MISSING / AUSENTE: no hay dato válido. No implica ausencia de nieve.
- NOT_EVALUABLE: datos insuficientes o no compatibles para la métrica.

## 6. Incidencias y soporte

Registrar fecha/hora UTC, estación, variable, fuente, identificador de captura y mensaje de error. No adjuntar secretos, credenciales ni datos personales a incidencias o repositorios. El procedimiento de soporte, retención y contacto se fijará en el contrato del piloto.
