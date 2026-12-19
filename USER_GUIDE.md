# NIEVE — guía de uso para el piloto (borrador)

## Estado y alcance
Esta guía describe el flujo previsto para un piloto limitado a una estación/sector y una temporada. No certifica que todas las funciones estén desplegadas. La versión y capacidades efectivamente disponibles deben anotarse en EVIDENCE.md antes de cada entrega.

## Flujo de trabajo
1. Seleccionar estación/sector y periodo autorizado.
2. Seleccionar fuente y horizonte únicamente entre opciones realmente configuradas.
3. Comprobar procedencia, hora de observación/emisión, hora de ingestión, unidad, cobertura y estado de calidad.
4. Revisar faltantes y alertas; un estado SIN DATOS no equivale a SIN NIEVE.
5. Interpretar estimaciones como estimaciones, no como observaciones ni decisiones oficiales.
6. Exportar estado/incidencias solo cuando la exportación esté disponible y probar el fichero generado.
7. Registrar incidencias y cambios de configuración en el canal acordado con el responsable del piloto.

## Calidad de datos
Antes de modelar, verificar UTF-8/BOM y delimitador, esquema, unidades, zona horaria, duplicados, huecos, rangos físicos y metadatos de estación/sensor. Los registros rechazados deben quedar contabilizados y trazables; no se imputan silenciosamente.

## Aviso
**Modelo experimental; no sustituye avisos oficiales ni decisiones de seguridad.** No usar NIEVE para apertura/cierre, evacuación, control de avalanchas ni decisiones críticas.
