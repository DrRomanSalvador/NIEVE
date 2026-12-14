# RC1 — entrega comercial del MVP NIEVE

Fecha: 14 diciembre 2026  
Base: ec1071f5f60f813cca462bff706ba688295ae0c3  
Rama de entrega: release/mvp-shadow-sellable-20261214

## Dictamen de producto

La oferta que puede presentarse hoy es un **piloto técnico remunerado de evaluación en modo sombra**, con presupuesto individual. No se ofrece un predictor validado de apertura, tránsito, nieve o seguridad ni un sistema de explotación de estación.

El software permite explorar escenarios, consultar procedencia, visualizar catálogo sectorial y revisar ficheros geoespaciales aportados. El valor comercial defendible en esta fase es el inventario y control de calidad de datos, su trazabilidad y la evaluación técnica de integración.

## Alcance del piloto

Duración propuesta de 4–8 semanas, a confirmar en orden de trabajo. El alcance geográfico, datos, variables, fuentes, integraciones, soporte y entregables se acuerdan con cada estación.

Entregables:
- matriz de datos, fuentes, licencias, unidades y cobertura;
- entorno de evaluación en modo sombra;
- visor y registro de procedencia;
- análisis de geometrías y ficheros autorizados;
- informe de ausencias, calidad, incidencias y discrepancias;
- protocolo de comparación independiente, si hay observaciones comparables.

## Estado técnico de referencia

- [VERIFICADO] main = ec1071f5f60f813cca462bff706ba688295ae0c3.
- [VERIFICADO] CI #1088 / run 49301267638: workflow completed/success; siete jobs con conclusión success. La API mantiene commercial-package.status=in_progress pese a conclusion=success.
- [VERIFICADO] Railway deployment 51bf1b55-7a2c-44e7-bf4d-8d398137fa0f SUCCESS; NIEVE y Postgres ONLINE, 1/1 réplica; cero warnings, críticos y fallos recientes.
- [AUSENTE / NO VERIFICADO] GET de salud posterior al deployment; el transporte disponible no pudo acceder al host.
- [AUSENTE / NO VERIFICADO] Valor efectivo de PERSISTENCE_AUTO_INIT en Railway. El default del código es false.
- [VERIFICADO] Railway informa tablas con filas de catálogo, predicciones, snapshots, capturas y observaciones. Los recuentos no verifican exactitud ni validez científica.
- [VERIFICADO] No existe backup manual registrado.
- [VERIFICADO] El patch staged a7d5d092-cf0f-4fcc-80a8-898f4bc18daa añade un proxy TCP público 5432 y DATABASE_PUBLIC_URL; no está aplicado y no es necesario para el MVP.

## Licencias y proveedores

- Open-Meteo Free es solo para uso no comercial. La documentación oficial exige plan comercial para uso comercial. No consta una suscripción ni una clave comercial en este proyecto.
- OSM se publica bajo ODbL y requiere atribución.
- Los datos Sentinel de Copernicus tienen acceso abierto según su aviso legal; otros materiales del portal pueden tener condiciones distintas.
- Los datos del cliente solo se procesan con derechos y permisos suficientes.

Referencias:
- https://open-meteo.com/en/terms
- https://open-meteo.com/en/pricing
- https://www.openstreetmap.org/copyright
- https://cds.climate.copernicus.eu/licences/ec-sentinel
- https://dataspace.copernicus.eu/terms-and-conditions

## Matriz de aceptación

La matriz T1–T12 está definida en docs/agent/GATES.md. El estado resumido es:
- PASS documental: oferta, capacidades, demo/CI, claims y paquete comercial.
- PASS condicional: deployment de Railway, con health GET post-deploy no verificado.
- PARTIAL: persistencia runtime, seguridad de infraestructura y geoespacial con datos reales.
- PENDING proveedor/cliente: licencia meteorológica comercial o feed del cliente, tarifa, revisión jurídica, datos independientes y métricas de aceptación.

## Precio y contratación

No existe precio aprobado ni tarifa histórica acordada. El presupuesto debe calcularse por alcance, integración, duración, soporte y costes de proveedor. No se inventa una cifra.

El acuerdo y el aviso funcional siguen siendo borradores. Esta entrega permite emitir una propuesta técnica; no sustituye revisión jurídica, cumplimentación de partes, protección de datos ni firma.

## Criterio de uso

Todas las pruebas de demostración utilizan fixtures identificados. El modo sombra no interviene en apertura/cierre, remontes, seguridad, rescate ni decisiones operativas. Sin datos independientes no se declara desempeño científico.

## Próxima transición

Para pasar de oferta a piloto real: acordar estación y alcance, habilitar una fuente meteorológica comercial o feed del cliente, obtener datos y permisos, revisar el acuerdo y el aviso, y fijar métricas antes de observar resultados.
