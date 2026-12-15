# NIEVE 0.6.1 — oferta de piloto técnico en modo sombra

**Modalidad comercial disponible:** servicio de evaluación técnica, con presupuesto individual y alcance cerrado antes de contratar.  
**Duración orientativa existente:** 4–8 semanas.  
**Estado científico:** experimental; no validado para decisiones operativas.  
**Ámbito:** panel ejecutivo P0 de Formigal y panel P1 de consulta de fuentes públicas, con cobertura propia de cada fuente.

## Qué se puede contratar ahora

Un piloto de evaluación de datos y trazabilidad para una estación u operador. El objeto del piloto es revisar qué información pública existe, qué puede consultarse, con qué cobertura y frescura, bajo qué licencia y con qué limitaciones. El sistema funciona en modo sombra y no interviene en la explotación de la estación.

Entregables:
1. Inventario de fuentes, titulares, endpoints, licencias declaradas, requisitos de acceso y restricciones.
2. Panel web de consulta de fuentes públicas, con estado de disponibilidad y procedencia por fuente.
3. Revisión de históricos y productos que los conectores puedan recuperar y validar en el alcance contratado.
4. Registro de ausencias, errores, cobertura temporal/espacial y discrepancias.
5. Informe final de hallazgos, riesgos de reutilización y requisitos para una fase posterior de integración o validación.

El comprador recibe una evaluación reproducible del estado de los datos y de la integración disponible; no una garantía de que todos los proveedores estén activos ni una predicción de nieve validada.

## Qué incluye el software

### P1 — fuentes públicas y procedencia

La interfaz incorpora un panel de fuentes y herramientas de consulta para AEMET, archivos públicos de nieve, MITECO/ERHIN, SAIH Ebro, Copernicus CLMS, ICEARAGON/IGEAR y CNIG/IGN. Cada fuente tiene un alcance diferente: consulta de datos, recuperación de payload bruto, descubrimiento de catálogo, procesamiento de históricos o consulta de ráster. No deben presentarse todas como feeds continuos ni como observaciones homogéneas.

El registro de fuentes conserva estado y límites. Los estados DISCOVERED, LISTA_SIN_CLAVE, TERMS_REVIEW, TECHNICAL_PROBE, SCHEMA_VALIDATED, VALUE_REVIEW, ACTIVE y REJECTED no son equivalentes. Acceso público no acredita por sí mismo derechos de uso comercial.

### P0 — herramientas ejecutivas

Incluye escenarios hipotéticos, libro local de decisiones, exportación JSON/CSV y consulta determinista de evidencia. Los escenarios son entradas del usuario, no observaciones. El libro de decisiones reside en el almacenamiento local del navegador: no es multiusuario, no se sincroniza con PostgreSQL y el campo de responsable no autentica identidad.

### Motor meteorológico/nivológico

El modo por defecto del código es DEMO sintético. Las salidas del motor y sus indicadores de continuidad/ROS son modelados, no calibrados ni validados de forma independiente. La previsión Open-Meteo solo se puede utilizar con plan comercial, clave y endpoint comercial configurados; es una previsión meteorológica, no una observación de estación. El endpoint gratuito no se utilizará en un servicio de pago.

La capa P1 de fuentes públicas no se conecta automáticamente al motor para producir predicciones por pista. El adaptador ECMWF IFS/AIFS está integrado en main como opt-in, pero solo existe evidencia de un ciclo distinto; la activación exige tres ciclos distintos, revisión de valores y esquema en staging. ECMWF_OPEN_DATA_ENABLED tiene default false, no aparece en el inventario de variables compartidas de Railway y la migración NWP no se ha aplicado en producción. No se ofrece como feed activo. No se vende como predicción de apertura, transitabilidad o estado del manto.

## Alcance geográfico y semántica

- El panel ejecutivo/modelado P0 está limitado a Formigal.
- El panel P1 consulta fuentes con cobertura que puede incluir Formigal, Panticosa y la cuenca del Gállego; cada resultado conserva su ámbito real. No implica que el modelo P0 cubra esas áreas.
- El catálogo sectorial no equivale a geometría GPS certificada. La cartografía comunitaria no es trazado oficial de la estación.
- MDT representa elevación del terreno desnudo; productos satelitales de cobertura no miden espesor de nieve; datos de cuenca o estación no son mediciones de todas las pistas.

## Exclusiones expresas

No incluye decisión de apertura/cierre, seguridad, rescate, peligro de aludes, estabilidad del manto, autorización de actividades ni control de remontes. No incluye integración con SCADA, pisanieves, producción de nieve, agua, energía, ventas, CRM, turnos o finanzas internas. No incluye garantía de disponibilidad de proveedores, precisión, ahorro, reducción de costes ni mejora de resultados.

No hay backtest científico externo con observaciones independientes, partición temporal y métricas acordadas. No hay calibración independiente por pista de espesor, densidad, continuidad o estabilidad. No hay feed oficial de apertura/cierre.

## Licencias y requisitos de contratación

- Open-Meteo: solo se incorpora a una prestación de pago con plan comercial y endpoint/clave autorizados. Si no está configurado, el modo de demo sintético no se presenta como dato real.
- Aramón: el parte público no se redistribuye ni se incorpora a entregables comerciales hasta verificar derechos de reutilización aplicables.
- AEMET, SAIH, Copernicus, CNIG, ICEARAGON y demás proveedores: se revisan los términos del producto concreto, atribución, acceso, cuotas y redistribución antes de activarlo comercialmente.
- Los datos aportados por el cliente requieren autorización, procedencia, unidades, fechas y alcance de uso. No se incorporan datos personales innecesarios.

## Condiciones económicas y contractuales

No hay tarifa publicada ni precio aprobado en el repositorio. La propuesta económica se emite tras delimitar estación, fuentes, entregables, duración y datos del cliente. El acuerdo de piloto contiene campos pendientes de partes, precio, impuestos, responsabilidades, tratamiento de datos, propiedad intelectual y terminación; requiere cumplimentación y revisión jurídica antes de firma o cobro.



Acceso público no implica derecho comercial. No hay espesor medido en cada pista ni calibración independiente por pista. Sin observaciones independientes, no se declara precisión científica; no se toman decisiones operativas con las salidas del sistema.

## Criterios de aceptación propuestos

1. Entrega del inventario de fuentes y matriz de licencia/acceso con estados explícitos.
2. Reproducción de las consultas acordadas y registro de fecha, resultado, procedencia y error.
3. Identificación de datos ausentes, sintéticos, caducados, degradados y no verificables sin imputarlos a cero.
4. Informe de cobertura y limitaciones, separado por proveedor y escala.
5. Aprobación por el cliente del inventario y del informe. No se acepta el piloto por una cifra de precisión predictiva, porque no existe una validación independiente que permita prometerla.

## Estado de producción observado — 15 diciembre 2026

[VERIFICADO] Railway informa NIEVE y PostgreSQL ONLINE, una réplica cada uno, sin fallos recientes ni avisos activos. El último deployment de NIEVE es SUCCESS, ID ccce1e16-d551-46c5-9f94-b4c7f1b1ae69, sobre SHA b5393e045d04d5d6d3b79437fa36fc49b0f18e9f.

[VERIFICADO] El job w42-audit de CI main #1543 ejecutó GET de solo lectura a /api/health, /ready y /api/metadata después del deployment y confirmó build_sha=b5393e045d04d5d6d3b79437fa36fc49b0f18e9f, /ready=ready, PERSISTENCE_AUTO_INIT=false, DATA_MODE=demo, INGESTION_SCHEDULER_ENABLED=false, ENABLE_GEOPROCESSING_API=false y commercial_forecast_configured=false. El job valida el SHA desplegado exacto; no ejecuta escrituras de prueba.

## Material de entrega

- release/NivoFusion-Pyrenees_Sales_Deck_8_Slides.pptx
- release/NivoFusion-Pyrenees_One_Pager.pdf
- release/NivoFusion-Pyrenees_Guia_Usuario_ES.pdf
- release/BUILD_MANIFEST.txt

Las capturas Playwright de la guía son fixtures de interfaz, no evidencia meteorológica ni nivológica real.