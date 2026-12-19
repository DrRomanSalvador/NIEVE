# Estado del producto — NIEVE

**Release candidate:** MVP de evaluación en modo sombra.  
**Versión de software base:** 0.6.1.  
**Ámbito comercial de esta entrega:** Formigal.

## Incluido

- Visor web en español.
- Adaptador de previsión Open-Meteo comercial con procedencia y estado de disponibilidad, habilitado solo con plan y clave; modo sintético por defecto.
- Parte público de nieve Aramón cuando está disponible, con alcance sectorial.
- Catálogo de Formigal y filtros por sector/dificultad.
- Cinco horizontes discretos: 24 h, 48 h, 72 h, 7 días y 14 días.
- Indicadores modelados de continuidad física y cribado ROS.
- Identidad de snapshot y captura, SHA-256 canónico y comparación cuando existe historial.
- Readiness de persistencia mediante `GET /ready`.
- Esquema por sectores, sin geometría geográfica.

## Excluido expresamente

- Scheduler de ingesta automática y router geoespacial desactivados por defecto; no hay consultas Overpass ni persistencia periódica de Fase 5 en este MVP.

- Panticosa.
- Mapa geográfico, teselas, trazados GPS y cartografía offline.
- Integración de DEM, Sentinel-1/2 y procesamiento de píxeles en la interfaz principal.
- Carga y validación de datos de estación de Fase 5.
- Apertura/cierre, estado operativo, transitabilidad, seguridad y peligro de aludes.
- Validación científica independiente, calibración por pista y backtest externo.

Las funciones excluidas no se simulan ni se sustituyen por datos sintéticos en producción.

## Datos y límites

La previsión Open-Meteo comercial requiere `OPEN_METEO_API_KEY` y `OPEN_METEO_BASE_URL` bajo `customer-api.open-meteo.com`. El endpoint gratuito no se utiliza en modo comercial. Sin clave y endpoint comerciales, el backend permanece en demostración sintética; el estado efectivo de las variables de Railway no está verificado.

Los nombres y la dificultad del catálogo son una transcripción del parte público de Aramón. El inventario no está certificado como completo. Las cotas heredadas son proxies internos no verificados; no se muestran como altitudes medidas. No hay geometría GPS individual validada ni longitudes verificadas por pista.

Open-Meteo aporta previsión, no observación de estación. El parte de nieve tiene alcance sectorial. Los indicadores del modelo son [MODELADO]; los datos sintéticos son [FIXTURE]. Ninguna de estas salidas está validada para decisiones de explotación.

## Oferta comercial admisible

Piloto de evaluación técnica de 4–8 semanas, en modo sombra, sujeto a acuerdo específico, licencia de datos, responsables designados y revisión jurídica. Entregables propuestos: inventario de fuentes, informe de cobertura, registro de capturas, análisis de discrepancias y evaluación de funcionamiento técnico.

**No se publica precio ni se promete precisión, ahorro, apertura o mejora de decisiones.** Precio, impuestos, entidad contratante y condiciones deben acordarse antes de aceptar un pedido.

## Release gates

El candidato solo se declara listo tras CI exacta sobre el SHA de la PR, auditoría de dependencias y secretos, comprobación de accesibilidad y ejecución E2E. El estado ONLINE de Railway no sustituye un GET funcional de `/ready` ni una verificación de la aplicación.
