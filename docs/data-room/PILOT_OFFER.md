# Propuesta de piloto NIEVE

**Propuesta económica:** 12.500 € + IVA  
**Duración propuesta:** 6 semanas  
**Forma de pago propuesta:** 50 % al inicio y 50 % contra aceptación de entregables.  
**Estado:** borrador comercial; no constituye oferta aceptada, contrato firmado ni compromiso de disponibilidad de fuentes.

## Objeto

Desarrollar y evaluar un piloto de apoyo a decisiones nivometeorológicas para dos ámbitos de referencia: Formigal y Panticosa. El sistema presentará información de fuentes públicas con procedencia, frescura y calidad explícitas, y separará observaciones, previsiones, productos satelitales y reanálisis.

## Alcance propuesto

1. Dos fichas de estación: Formigal-Sarrios (AEMET 9445L) y Panticosa-Petrosos (AEMET 9451F).
2. Dashboard con temperatura, precipitación, nieve, viento y SWE únicamente cuando cada variable esté disponible y su semántica esté confirmada.
3. Forecast multimodelo de hasta 15 días en pasos de 6 horas, sujeto a disponibilidad efectiva del proveedor, cobertura y licencia.
4. Incertidumbre y escenarios cuando existan miembros ensemble utilizables; percentiles identificados como productos de modelo.
5. Capas de nieve satelital y BPA con escala, fecha, QA y limitaciones.
6. Exportación CSV/PDF con fuente, timestamp, unidad, calidad y licencia.
7. Informe final de cobertura, disponibilidad, incidencias y evaluación estadística que sea posible con los datos independientes aportados u obtenidos legalmente.
8. Una sesión de formación y soporte durante el periodo del piloto.

## Exclusiones expresas

- Datos internos, pistas, remontes, webcams, cartografía privada o estados operativos de Aramón sin autorización escrita.
- Promesa de validación científica cerrada antes de disponer de observaciones independientes suficientes.
- Garantía de continuidad, disponibilidad, latencia o SLA de fuentes públicas gratuitas.
- Recomendaciones de apertura de pistas, seguridad de personas o decisiones de aludes.
- ERHIN de campo sin autorización y licencia aplicable.
- Redistribución de productos o datos cuando los términos del proveedor no lo permitan.
- Integraciones, estaciones, variables, resoluciones o entregables fuera del alcance enumerado.

## Hitos y aceptación

| Semana | Entregable | Criterio |
|---|---|---|
| 1 | Inventario de fuentes, accesos, licencias y esquema | Fuentes clasificadas; bloqueos y claves identificados |
| 2 | Ingesta y normalización | Raw preservado; UTC/SI; QC y nulls explícitos |
| 3 | Forecast y satélite | Ciclos, leads, miembros, adquisición y QA trazables |
| 4 | Dashboard y exportación | Ambas estaciones visibles; errores/stale expuestos |
| 5 | Evaluación | Backtest temporal solo si existe dataset independiente suficiente |
| 6 | Entrega y formación | ZIP reproducible, documentación, demo y acta de aceptación |

Los hitos se replanifican si el proveedor no ofrece datos, el titular no facilita credenciales o no se pueden verificar los derechos de reutilización. Un endpoint público accesible no implica por sí mismo permiso de redistribución comercial.

## Precio y condiciones

Precio total propuesto: **12.500 € + IVA**.  
Pago: **6.250 € + IVA** a la firma/inicio y **6.250 € + IVA** tras aceptación de entregables.

La anualidad posterior de 18.000–24.000 € es un objetivo de negociación no vinculante, no una tarifa aprobada ni una renovación automática.

## Condiciones previas

- Identificación de la entidad contratante y representante con capacidad de firma.
- Aprobación del alcance y calendario.
- Entrega de claves y permisos por canales seguros, cuando sean necesarios.
- Autorización escrita para cualquier dato o activo privado del operador.
- Aceptación de que los datos públicos pueden sufrir interrupciones y cambios de formato.

## Estado

Documento de propuesta para revisión. No contiene datos bancarios, identificación de partes ni cláusulas jurídicas específicas; requiere revisión legal antes de firma.
