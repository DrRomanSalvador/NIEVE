# NIEVE — Alertas y apoyo a decisiones

**Estado:** componente de prototipo. No es un sistema certificado de seguridad, ni una evaluación por pista, ni una garantía de disponibilidad.

## Fuentes oficiales separadas

### AEMET — avisos meteorológicos CAP

- Endpoint interno: `GET /api/v1/alerts/official`.
- Ámbito: Pirineo oscense, según el canal oficial consultado.
- La interfaz consulta cada 60 segundos. El adaptador de servidor conserva una caché de 120 segundos; por tanto, el intervalo de consulta de la interfaz no equivale a latencia garantizada del proveedor.
- Se muestran severidad, urgencia, certeza, validez, ámbito, descripción, instrucciones y enlace de origen. La activación respeta `effective`, `onset` y `expires` del mensaje CAP: los avisos futuros se muestran en una sección separada como programados, los caducados no se activan y las marcas temporales sin zona horaria se tratan como desconocidas.
- Un feed no disponible, una respuesta inválida o un fallo de consulta se representa como **estado desconocido**, nunca como cero avisos.
- Si falla una actualización, la última respuesta del navegador puede permanecer visible solo con la marca **NO VERIFICADO**.
- La página oficial de AEMET autoriza la reutilización y reproducción de sus avisos citando a AEMET como autora: https://www.aemet.es/es/rss_info/avisos/arn.

### Aragón — boletín regional de peligro de aludes CAAML

- Endpoint interno: `GET /api/v1/avalanche/aragon`.
- Se conservan la validez, los grados publicados, los problemas típicos y las referencias originales de altitud/orientación.
- Los niveles 1–5 se presentan con las denominaciones oficiales de la escala europea: Débil, Limitado, Notable, Fuerte y Muy fuerte. Son categorías, no una variable lineal ni una probabilidad calculada.
- Las referencias CAAML de altitud y orientación se muestran como identificadores originales; no se convierten en bandas de terreno ni se asignan a pistas.
- La interfaz consulta cada 30 minutos. El boletín es regional y su publicación habitual es diaria; no es una observación en tiempo real de cada ladera.
- Si el feed no está disponible, no contiene información utilizable o está bloqueado por licencia, el peligro se representa como **desconocido**, nunca como nivel 1.
- La interfaz enlaza únicamente a la página de inicio oficial: https://aludes.aragon.es/.
- **Restricción comercial:** la página de datos abiertos declara acceso libre a los datos, pero el aviso legal prohíbe la reproducción, distribución, transformación o explotación comercial sin autorización previa y expresa por escrito. Se adopta la interpretación conservadora: con `PILOT_COMMERCIAL_MODE=true`, la descarga queda deshabilitada salvo que `ARAGON_AVALANCHE_COMMERCIAL_REUSE_AUTHORIZED=true` se configure después de obtener esa autorización escrita. No activar ese indicador por mera intención de comercializar.
- Referencias legales: https://aludes.aragon.es/open-data/ y https://aludes.aragon.es/aviso-legal/.

### Alertas del modelo NIEVE

Las alertas del modelo permanecen separadas de los avisos oficiales. El motor nivológico continúa experimental y no calibrado; sus señales no deben presentarse como avisos oficiales ni como decisiones de seguridad.

## Reglas de presentación y abstención

1. No disponible, inválido, sin contenido utilizable o caducado no significa cero riesgo.
2. Una respuesta anterior se conserva solo si queda marcada como no verificada.
3. No se combinan los grados CAP y los niveles de aludes en una puntuación sintética.
4. No se proyecta un aviso regional a una pista concreta sin una relación geoespacial validada.
5. No se emiten recomendaciones automáticas de apertura/cierre, fabricación de nieve o seguridad.
6. La pantalla requiere estar abierta para consultar y actualizar. No implementa notificaciones push, correo, SMS ni SLA de entrega.
7. El funcionamiento de CI prueba contratos y comportamiento de software, no disponibilidad del proveedor, exactitud científica ni funcionamiento en producción.

## Limitaciones pendientes

- No hay validación científica independiente ni backtest operacional suficiente.
- No hay observaciones históricas originales emparejadas con archivos históricos de previsiones para calibrar las alertas/modelos de nieve.
- No hay telemetría de cañones, bombas, depósitos, caudales, energía ni restricciones reales de producción.
- No hay medición nivológica individual por pista ni geometría oficial completa para todas las pistas.
- No hay autenticación individual, roles, aislamiento multi-organización ni auditoría completa de decisiones de operador.
- Railway permanece detenido; no se ha verificado un despliegue activo ni una disponibilidad 24/7.

Este componente aporta una capa de consulta y trazabilidad de avisos oficiales. No demuestra fiabilidad superior a soluciones comerciales ni justifica por sí solo una valoración comercial superior a 10.000 €.
