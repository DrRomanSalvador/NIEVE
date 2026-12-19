# Propuesta de piloto NIEVE

**Precio propuesto:** 12.500 € + IVA  
**Duración objetivo:** 6 semanas desde la aceptación de accesos y fuentes  
**Estado:** propuesta comercial condicionada; no es una oferta aceptada, contrato firmado ni valoración independiente.

## Objeto y alcance contratables

Construir y entregar un piloto de monitorización y análisis nivometeorológico para Formigal y Panticosa, con trazabilidad de datos, estado de frescura y separación explícita entre observaciones, previsiones, productos satelitales, reanálisis y estimaciones del modelo.

El alcance final se congela en la semana 1 mediante un inventario de fuentes, variables, cobertura temporal/espacial, derechos y criterios de aceptación. No se promete una variable o fuente antes de verificar que existe acceso legal y técnicamente operativo.

## Entregables

1. **Auditoría de datos y derechos:** registro de fuentes, términos aplicables, atribución, restricciones de redistribución, cobertura y evidencia de acceso.
2. **Ingesta trazable:** adaptadores para las fuentes que superen el gate de acceso; preservación de payload o referencia original, checksum, timestamps UTC, unidades, QC y errores.
3. **Producto de consulta:** dashboard para las dos áreas que muestre valores disponibles, fuente, tipo de dato, hora válida, última actualización, frescura y estado stale/unavailable.
4. **Forecast:** solo proveedores/modelos que estén efectivamente integrados, persistidos y autorizados. Se mostrarán ciclo, lead time, resolución, variables y limitaciones. No se garantiza horizonte de 15 días ni cadencia de 6 horas: dependerán del producto de proveedor realmente disponible y probado.
5. **Exportación:** CSV y/o PDF de los datos disponibles, con procedencia y metadatos de calidad/licencia.
6. **Evaluación técnica:** informe de cobertura, disponibilidad, fallos y reproducibilidad. Backtest y métricas predictivas únicamente si se obtiene un dataset independiente suficiente y compatible.
7. **Entrega reproducible:** código fuente de la rama acordada, instrucciones de instalación, configuración de entorno sin secretos, pruebas ejecutables y manifiesto de artefactos.
8. **Transferencia:** sesión de formación y acta de entrega con incidencias y limitaciones conocidas.

## Exclusiones y límites

- No se garantiza disponibilidad continua, latencia ni SLA de fuentes públicas de terceros.
- No se ofrece predicción validada de espesor, SWE, ROS, apertura de pistas o seguridad de personas mientras no se superen los gates científicos correspondientes.
- No se incluyen datos internos, geometrías privadas, pistas, remontes, webcams ni estados operativos de Aramón sin autorización escrita.
- No se redistribuyen datos o productos cuando sus términos no lo permitan.
- No se incluye ERHIN de campo, SAIH restringido ni otra fuente que requiera autorización no concedida.
- No se considera una descarga puntual como integración operativa: la fuente debe pasar adquisición, normalización, persistencia, observabilidad y pruebas.

## Hitos y aceptación

| Semana | Entregable | Criterio verificable |
|---|---|---|
| 1 | Inventario y alcance congelado | Cada fuente/variable marcada como habilitada, condicionada o excluida; términos y accesos registrados |
| 2 | Ingesta inicial | Fixtures y pruebas de contrato; payload real solo cuando exista acceso autorizado |
| 3 | Persistencia y calidad | Timestamps UTC, unidades, QC, deduplicación, checksum y tratamiento de fallos |
| 4 | Dashboard y exportación | Ambas áreas identificadas; estados stale/unavailable visibles; exportación reproducible |
| 5 | Evaluación | Pruebas de integración y disponibilidad; backtest solo si hay verdad de referencia suficiente |
| 6 | Entrega | Instalación reproducible, pruebas, manifiesto, documentación y acta de aceptación |

Los hitos se replanifican si no se facilitan credenciales, permisos, datos o derechos necesarios. Si una fuente no supera el gate, se excluye o se sustituye únicamente por otra fuente con derechos y comportamiento demostrados; no se simula disponibilidad real.

## Precio y pagos

**12.500 € + IVA**, sujetos a contrato y alcance congelado.  
- 50 % al inicio: 6.250 € + IVA.
- 50 % contra aceptación de los entregables definidos en el alcance congelado.

Cualquier cambio material de alcance requiere aprobación escrita y presupuesto separado. No se afirma que este precio constituya una tasación del software ni que exista comprador dispuesto a pagarlo.

## Condiciones previas

- Identificación de las partes y representantes.
- Aprobación escrita del alcance, criterios de aceptación y calendario.
- Entrega segura de credenciales cuando sean necesarias.
- Autorización escrita para cualquier activo privado.
- Revisión legal del contrato, propiedad intelectual, licencias de terceros, tratamiento de datos y límites de responsabilidad.

## Estado de madurez

A la fecha de esta propuesta, el repositorio documenta que el predictor no ha superado validación científica independiente, que varios feeds no están configurados y que el paquete comercial no está generado ni verificado. Por tanto, este documento es una propuesta de desarrollo y entrega condicionada, no la descripción de un producto terminado.
