# NivoFusion-Pyrenees — oferta MVP comercial 0.6.1

**Producto:** NIEVE / NivoFusion-Pyrenees  
**Modalidad comercial:** piloto técnico de evaluación en modo sombra.  
**Duración propuesta:** 4–8 semanas, acordada en el alcance particular.  
**Estado:** oferta comercializable como evaluación técnica; no como sistema predictivo operativo.

## 1. Propuesta

NIEVE organiza en un visor común datos meteorológicos, catálogo sectorial, indicadores modelados y procedencia de las capturas. El piloto evalúa la disponibilidad, calidad, cobertura y trazabilidad de los datos de una estación y documenta qué análisis pueden sostenerse con la evidencia realmente aportada.

El objetivo del piloto no es decidir apertura o cierre. Es comprobar si las fuentes y observaciones disponibles permiten construir un flujo de datos trazable y un protocolo posterior de comparación independiente.

## 2. Qué recibe el cliente

1. Reunión de alcance y matriz de datos, fuentes, licencias y responsables.
2. Configuración de un entorno de evaluación para el área acordada.
3. Catálogo sectorial y visor de escenarios con cinco horizontes discretos.
4. Registro de procedencia, identidad de snapshots y estado de disponibilidad.
5. Revisión de geometrías, tracks y observaciones que el cliente esté autorizado a facilitar.
6. Informe final con cobertura, calidad, ausencias, incidencias, discrepancias y próximos pasos.

El contenido exacto se fija en una orden de trabajo. No se promete una variable, integración o fuente hasta verificar su formato, licencia, cobertura y acceso.

## 3. Qué incluye el software hoy

- API FastAPI y visor web.
- Persistencia PostgreSQL/PostGIS y readiness.
- Escenarios Monte Carlo y cinco horizontes: 24 h, 48 h, 72 h, 7 días y 14 días.
- Indicadores modelados de continuidad física y cribado ROS.
- Procedencia meteorológica y referencias separadas de snapshot y capture.
- Herramientas geoespaciales para análisis en memoria de GPX/GeoJSON/CSV, DEM GeoTIFF/COG y productos Sentinel con metadatos compatibles.

La presencia de un adaptador o formulario no significa que exista una fuente real conectada, un archivo procesado o una calibración de campo.

## 4. Datos y licencias

El cliente aporta o autoriza las geometrías, observaciones y feeds que se incorporen. Cada fuente debe tener responsable, licencia, permiso de uso comercial, atribución, frecuencia, cobertura y limitaciones documentadas.

**Open-Meteo:** la API gratuita es solo para uso no comercial. Un piloto remunerado no debe utilizar ese endpoint gratuito. Para utilizar Open-Meteo en un servicio comercial se requiere su plan comercial y endpoint/clave correspondiente, o sustituirlo por una fuente con derechos comerciales adecuados. No consta una suscripción comercial ni una clave en este proyecto.

**OpenStreetMap:** datos ODbL con atribución; se debe revisar el efecto de compartir bases derivadas y distinguir los datos de la licencia de las teselas cartográficas.

**Copernicus Sentinel:** datos Sentinel con acceso abierto según su aviso legal; no asumir que todo el contenido del portal comparte esas condiciones.

La selección de fuente meteorológica queda cerrada en la orden de trabajo tras verificar licencia, atribución, acceso y esquema. Una API key o credencial no se crea ni se presume.

Referencias:
- https://open-meteo.com/en/terms
- https://open-meteo.com/en/pricing
- https://www.openstreetmap.org/copyright
- https://dataspace.copernicus.eu/terms-and-conditions
- https://cds.climate.copernicus.eu/licences/ec-sentinel

## 5. Requisitos del cliente

- Responsable técnico y contacto operativo.
- Alcance geográfico y geometrías cuya reutilización esté autorizada.
- Datos fechados, con unidades, método de medida, ubicación y control de calidad.
- Fuente meteorológica con licencia comercial o feed del cliente con permiso suficiente.
- Registros independientes para comparar resultados cuando se pretenda evaluar desempeño científico.
- Confirmación de las condiciones de tratamiento, retención y borrado de datos.

No introducir datos personales salvo que exista una base jurídica, acuerdo y revisión específica.

## 6. Fuera de alcance

- Automatización de apertura/cierre, remontes o señalización.
- Seguridad, rescate, peligro de aludes o estabilidad del manto.
- Predicción validada de transitabilidad, apertura o estado físico de una pista.
- Integración con sistemas operativos de la estación.
- Garantías de precisión, disponibilidad, ahorro o mejora de resultados.
- Calibración científica sin observaciones independientes y protocolo acordado.

## 7. Método de trabajo

**Inicio:** inventario de datos, permisos, unidades y cobertura.  
**Integración:** conexión de fuentes autorizadas, normalización temporal y registro de procedencia.  
**Modo sombra:** ejecución sin influir en decisiones operativas; registro de ausencias e incidencias.  
**Evaluación:** comparación con observaciones independientes, solo cuando miden la misma variable, unidad, lugar y ventana temporal.  
**Cierre:** informe de resultados, límites y recomendación técnica.

Las métricas y umbrales se acuerdan antes de analizar datos. Sin observaciones independientes suficientes, el piloto evalúa únicamente funcionamiento técnico, cobertura y trazabilidad.

## 8. Condiciones comerciales

No existe una tarifa aprobada ni un precio acordado en el repositorio. La propuesta económica se emite como presupuesto cerrado tras definir:
- estación, área y número de sectores;
- fuentes, volumen y frecuencia de datos;
- integraciones y trabajo de normalización;
- duración, soporte y entregables;
- costes de proveedores externos y licencias.

No se publican cifras inventadas ni se presupone que los costes de terceros estén incluidos.

El documento docs/PILOT_AGREEMENT_DRAFT.md es un borrador no vinculante. Precio, impuestos, responsabilidades, protección de datos, propiedad intelectual, seguros y terminación requieren cumplimentación y revisión jurídica antes de firma.

## 9. Estado técnico de la versión de referencia

- [VERIFICADO] Main: ec1071f5f60f813cca462bff706ba688295ae0c3.
- [VERIFICADO] CI post-merge #1088, run 49301267638: conclusión global success; siete conclusiones de jobs success. El estado del job commercial-package aparece como in_progress pese a su conclusión success.
- [VERIFICADO] Railway deployment 51bf1b55-7a2c-44e7-bf4d-8d398137fa0f: SUCCESS; NIEVE y Postgres ONLINE, 1/1 réplica cada uno; cero warnings, críticos y fallos recientes.
- [AUSENTE / NO VERIFICADO] Health GET posterior al despliegue no completado por limitación de acceso al host.
- [AUSENTE / NO VERIFICADO] Valor efectivo de PERSISTENCE_AUTO_INIT en runtime.
- [VERIFICADO] El patch staged de Railway añade proxy TCP público 5432 y DATABASE_PUBLIC_URL; no se ha aplicado.
- [VERIFICADO] No hay backup manual registrado en Railway.

## 10. Criterio de aceptación

La aceptación del piloto no se basa en que el modelo produzca un resultado, sino en:
- fuentes autorizadas y trazables;
- cobertura y completitud cuantificadas;
- unidades y timestamps coherentes;
- separación entre observación, previsión, modelado y fixture;
- registro de errores y ausencias;
- comparación independiente cuando exista dato comparable;
- informe final reproducible.

**Estado comercial:** puede emitirse hoy una propuesta de piloto técnico en modo sombra, con presupuesto individual. No debe venderse como predictor validado ni como sistema operativo. La puesta en marcha con datos reales exige confirmar licencias, fuentes, datos del cliente y condiciones jurídicas.
