# NIEVE — NivoFusion Pyrenees

**Plataforma de inteligencia predictiva y planificación operativa para estaciones de montaña.** El objetivo de producto es convertir previsiones de nieve, meteorología y demanda en decisiones anticipadas sobre afluencia, capacidad, personal, turnos y producción de nieve.

## Problema operativo

La variabilidad de la nieve y del tiempo afecta a la afluencia y a la capacidad esquiable. La decisión económica no es solo estimar nieve: es dimensionar recursos por estación, zona, actividad y semana, con suficiente antelación y cuantificando el coste de quedarse corto o sobredimensionar.

## Producto objetivo

1. **Nieve y meteorología:** observaciones, previsión multimodelo, satélite, topografía y evolución del manto, con procedencia, incertidumbre y escala explícitas.
2. **Demanda:** forecast probabilístico de visitantes/esquiadores por estación, zona, día y franja; incorpora calendario, reservas/ventas anticipadas, meteorología, nieve, aperturas, capacidad e incidencias.
3. **Plantilla y turnos:** traduce demanda en carga por función y turno; optimiza dotación/coste bajo restricciones de convenio, jornada, descansos, cualificación, disponibilidad y mínimos operativos.
4. **Nieve producida:** recomienda ventanas y sectores según temperatura húmeda, meteorología, capacidad de equipos, agua, energía, permisos y límites ambientales.
5. **Decisión y aprendizaje:** escenarios, coste/servicio, explicación, aprobación humana, registro de overrides y comparación forecast-real.

La especificación funcional y los datos requeridos están en [docs/OPERATIONS_DEMAND_WORKFORCE_SNOWMAKING.md](docs/OPERATIONS_DEMAND_WORKFORCE_SNOWMAKING.md).

## Estado real de implementación

**[VERIFICADO]** La release actual incluye visor, catálogo y herramientas ejecutivas P0 de escenarios hipotéticos, registro local y exportación JSON/CSV. Hay adaptadores públicos de fuentes en desarrollo y derivados topográficos CNIG MDT05. Sentinel-2 L2A COG ya tiene integración en una rama fusionada reciente; ECMWF, ERHIN y calibración tienen líneas P1 independientes.

**[AUSENTE / NO VERIFICADO]** No hay todavía integración de datos internos Aramón de afluencia, ventas, reservas, plantilla, turnos, costes, colas, producción de nieve, agua o energía. No está implementado ni validado un forecast de demanda específico de Aramón, un optimizador de plantilla/turnos ni un optimizador de producción de nieve. No hay backtest operacional de ahorro.

La release de producción y las funciones integradas deben comprobarse por SHA; una especificación o PR abierta no equivale a una función desplegada. No se atribuye al runtime una capacidad que no haya superado CI y auditoría de despliegue.

## MVP comercial propuesto

El primer módulo vendible es **planificación semanal asistida en modo sombra**: forecast de afluencia con intervalos, escenarios de capacidad/nieve, conversión a necesidades de personal mediante ratios aprobados por el cliente, coste esperado y comparador contra planificación real. La optimización integrada de turnos y el módulo de nieve producida siguen etapas posteriores que requieren datos y restricciones operativas del cliente.

## Evidencia y validación

No se declara ahorro, rendimiento predictivo ni recomendación de plantilla demostrados sin dataset autorizado, backtest temporal/espacial, comparación con baseline, evaluación coste-servicio y shadow run. Los productos satelitales de cobertura no son mediciones directas de espesor/SWE. ERA5-Land es reanálisis de rejilla, no observación de pista.

## Ejecución local

Requisitos: Docker Engine, Docker Compose v2 y Python 3.

```bash
git clone https://github.com/DrRomanSalvador/NIEVE.git
cd NIEVE
./scripts/demo.sh
```

La demo local utiliza fixtures sintéticos. No representa afluencia, turnos ni costes reales de Aramón.
