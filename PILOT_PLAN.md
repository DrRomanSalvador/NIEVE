# Plan LIVE-ARAMON — Formigal y Panticosa

**Duración objetivo:** 8 semanas. **Estado:** bloqueado antes de integración comercial completa.  
**Responsable proveedor y responsable cliente:** por designar. No se ha recibido un dataset histórico de Aramón.

| Semana | Hito | Actividades | Puerta de salida |
|---|---|---|---|
| 1 | Derechos y fuentes | Autorización Aramón; catálogo de productos/licencias; responsable técnico; endpoints y frecuencias | Fuentes activables con términos y cobertura |
| 2 | Ingesta | Conectores por fuente; raw/normalizado/hash/timestamps; fallback; salud | Dos ciclos reproducibles por fuente |
| 3 | Persistencia | Esquema PostgreSQL para estaciones/sectores/pistas/remontes, observaciones, partes, forecasts, alertas y ejecuciones; append-only | Migración probada en DB aislada; backup/restore |
| 4 | Dashboard | Vista Formigal/Panticosa; estado vacío; frescura; cobertura; enlaces | Pruebas UI y accesibilidad |
| 5 | Alertas | Reglas configurables, deduplicación persistente, panel y email | 10 repeticiones idempotentes y prueba de email |
| 6 | Exportaciones | CSV/PDF con procedencia por dato | Ficheros descargados y reabiertos |
| 7 | Validación | 10 comparaciones oficiales; latencia, cobertura, discrepancias y fallbacks | Informe reproducible |
| 8 | Aceptación | Correcciones, manual, revisión legal y formación | Acta de aceptación del piloto |

## Bloqueos actuales
- Sin permiso comercial de extracción/almacenamiento de parte, estado de pistas/remontes, mapa o webcams Aramón.
- Open-Meteo Free excluido del piloto comercial; Open-Meteo comercial requiere gasto y clave.
- ECMWF Open Data tiene licencia comercial CC BY 4.0, pero su persistencia en producción está bloqueada por schema/migración pendiente.
- AEMET permite reutilización comercial con atribución; el adaptador del boletín histórico de 24 h ya existe, y la predicción diaria debe integrarse y probarse.
- Sin proveedor de correo/dominio/destinatarios configurados.
- Sin histórico append-only de cambios operativos de pistas/remontes.
- Sin 10 comparaciones de estado, latencia de publicación ni cobertura verificadas.
