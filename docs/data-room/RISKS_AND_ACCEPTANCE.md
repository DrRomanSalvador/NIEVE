# Riesgos y aceptación del piloto

## Riesgos principales

| Riesgo | Consecuencia | Mitigación / criterio |
|---|---|---|
| Credenciales AEMET ausentes | Sin observación live autenticada | Secretos del propietario y prueba real por estación |
| SAIH N014 y derechos no confirmados | No se puede afirmar observación nivológica local | Confirmación del titular, feed, semántica y términos |
| AIFS/ENS no consumidos por el motor | Forecast descargado pero no servido | Integración WeatherProvider y prueba de persistencia/lectura |
| Fuentes gratuitas degradadas | Huecos y datos stale | Caché last-known, estado explícito y sin SLA |
| Licencias/redistribución | Riesgo contractual | Gate por producto y exclusión del paquete hasta aprobación |
| Dataset independiente insuficiente | No hay backtest defendible | Mantener validación pendiente; solicitar series de referencia |
| Dependencia de Actions Free | Cuota mensual agotable | Medir minutos; no prometer 24/7 ni ejecución ilimitada |
| Demo sintética | Puede confundirse con operación real | Separación DEMO/LIVE y etiqueta permanente |
| Geometría privada del operador | Riesgo de derechos | OSM solo visual con atribución; no afirmar geometría oficial |
| Dependencias o endpoints de pago | Coste inesperado | Gasto bloqueado; fail-closed ante credenciales/planes no aprobados |

## Aceptación técnica mínima

- [ ] HEAD de la rama y CI verde, con logs y run ID.
- [ ] Prueba real de cada fuente declarada LIVE, con raw, checksum, timestamps y QC.
- [ ] AEMET 9445L y 9451F identificadas inequívocamente.
- [ ] SAIH N014 disponible y reutilizable, o claramente excluido.
- [ ] AIFS determinista y ENS persistidos y servidos con ciclo/lead/member.
- [ ] GFS contraste independiente y separado.
- [ ] CLMS/Sentinel con QA y cobertura verificables.
- [ ] Ninguna interpolación ni sustitución sintética silenciosa.
- [ ] Backtest temporal reproducible o declaración explícita de pendiente.
- [ ] Exportación CSV/PDF con procedencia.
- [ ] Paquete comercial inspeccionado y sin fuentes/credenciales excluidas.
- [ ] Capturas y guion de demo reproducibles en staging.
- [ ] Revisión de licencia y seguridad.

## Gate comercial

El piloto puede proponerse como proyecto de integración y evaluación condicionada. No debe comercializarse como predictor validado, servicio siempre disponible, observación en tiempo real garantizada ni sistema de seguridad hasta superar los criterios anteriores.
