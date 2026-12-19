# Plan del piloto NIEVE — 8 a 12 semanas

**Responsable proveedor:** equipo NIEVE, por designar formalmente.  
**Responsable cliente:** técnico de nieve/datos del operador, por designar.  
**Estado actual:** pre-piloto; no hay conjunto histórico del cliente recibido.

| Semana | Hito | Actividades | Puerta de salida |
|---|---|---|---|
| 1 | Alcance y gobernanza | Selección de una estación/sector y temporada; objetivos, variables, criterios y protocolo congelados; derechos y roles | Contrato, responsable y ámbito confirmados |
| 2 | Ingesta y auditoría | Recepción segura; encoding, esquema, unidades, huso horario, huecos, duplicados, rangos y QC | Dataset aceptado o incidencias documentadas |
| 3–4 | Preparación | Normalización temporal/espacial; trazabilidad; particiones cronológicas; baseline persistencia y climatología | Dataset versionado y partición sellada |
| 5–6 | Backtest | Ejecución reproducible; MAE/RMSE de profundidad; ROS precision/recall/FPR si hay etiquetas suficientes | Métricas calculadas sobre datos reales |
| 7–8 | Dashboard | Configuración del ámbito y fuentes; procedencia, freshness, estados vacíos y exportación | Pruebas funcionales y aceptación de usuario |
| 9–10 | Informe | Análisis de errores, estratos, límites, riesgos y recomendaciones de uso | Informe revisado técnicamente |
| 11–12 | Transferencia | Manual, formación, entrega y cierre | Acta de aceptación o lista de bloqueos |

## Dependencias críticas
- El cliente entrega datos históricos de una temporada completa, con calidad y derechos documentados.
- La fuente meteorológica y los productos externos tienen licencia aplicable al uso acordado.
- No se usa el parte de Aramón ni datos de terceros para redistribución sin autorización expresa.
- Los datos sintéticos quedan confinados a sandbox y pruebas, etiquetados SIMULATED_NOT_OBSERVED.

## Gestión de cambios
Cualquier ampliación de estaciones, temporadas, variables, integraciones o soporte se estima y contrata aparte. Un bloqueo de datos/licencia detiene el reloj del hito afectado.
