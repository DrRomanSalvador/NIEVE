# NIEVE — piloto técnico de datos y procedencia

**Oferta:** evaluación técnica de fuentes nivológicas públicas en modo sombra.  
**Duración orientativa:** 4–8 semanas. **Precio:** presupuesto individual tras delimitar alcance.

## Qué recibe la estación

- Panel web de consulta de fuentes públicas y su procedencia.
- Inventario de proveedor, cobertura, cadencia, acceso, licencia y estado.
- Revisión de históricos y productos que puedan recuperarse y validarse en el alcance acordado.
- Informe de frescura, ausencias, discrepancias y restricciones de reutilización.
- Recomendación de requisitos para una fase posterior de integración y validación.

## Qué incluye

**P1 — fuentes públicas:** herramientas de consulta y descubrimiento para AEMET, SAIH Ebro, MITECO/ERHIN, Copernicus CLMS, ICEARAGON/IGEAR y CNIG/IGN, además de referencias históricas públicas. La disponibilidad y profundidad varían por fuente; algunas consultas devuelven catálogo o payload bruto, no series normalizadas.

**P0 — herramientas ejecutivas:** escenarios hipotéticos, libro local de decisiones, exportación JSON/CSV y consulta determinista de evidencia. El libro se guarda en el navegador y no es multiusuario.

## Alcance y límites

El motor/modelado P0 se limita a Formigal. P1 consulta fuentes cuya cobertura puede abarcar Formigal, Panticosa y cuenca del Gállego, sin convertir esa cobertura en predicción por pista. El modo por defecto del motor es sintético; Open-Meteo solo se utiliza en un servicio de pago con plan comercial, clave y endpoint autorizados.

No hay calibración independiente por pista, backtest externo con observaciones independientes ni feed oficial de apertura/cierre. No se mide espesor por pista a partir de DEM, satélite o datos de cuenca.

**Solo modo sombra.** No se utiliza para apertura/cierre, seguridad, rescate, aludes, remontes ni decisiones de explotación.

## Condiciones

Acceso público no equivale a licencia comercial. Cada fuente se habilita tras revisar sus términos. El parte de Aramón requiere revisión de derechos antes de su reutilización comercial. El acuerdo, el precio, los impuestos, las partes y las responsabilidades se completan y revisan jurídicamente antes de firma o cobro.

**Aplicación:** https://nieve-production.up.railway.app/  
**Documentación técnica y límites:** docs/COMMERCIAL_MVP_0.6.1.md