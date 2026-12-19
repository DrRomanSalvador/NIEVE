# PILOT-READY — estado de puertas

**Corte:** 19-12-2026  
**STATUS: BLOQUEADO — documentación de propuesta preparada; piloto técnico y comercial no entregable todavía.**  
**Precio propuesto:** 9.500 €.

| Puerta | Estado | Motivo verificable |
|---|---|---|
| Datos | PARTIAL | Hay fuentes públicas con licencias de alcance limitado identificadas (ECMWF Open Data subset y cartografía ERHIN MITECO). Datos históricos del cliente no recibidos; AEMET requiere revisión del producto concreto; Aramón queda excluido por derechos no establecidos; Open-Meteo gratuito excluido del uso comercial. |
| Modelo | BLOCKED | Backtest independiente: NO_EVALUABLE, 0 pares compatibles. Sin métricas del predictor NIEVE para profundidad ni ROS. El benchmark ERHIN anual no es validación del predictor. |
| Producto | PARTIAL | Dashboard desplegado; onboarding de cliente, carga histórica, roles, auditoría de cambios, exportación y dashboard configurado no acreditados como completos y probados. |
| Seguridad | PARTIAL | Repositorio privado y servicios Railway desplegados. Secretos redacted/no accesibles, no hay restore verificado, no se han certificado roles, logs ni pruebas E2E de carga. |
| Legal | BLOCKED | Revisión jurídica, contrato, tratamiento de datos, propiedad intelectual, responsabilidad, retención y derechos de datos del cliente pendientes. |
| Entrega | PARTIAL | Propuesta, plan, informe, manual, licencias, estado de seguridad, evidencia y one-pager preparados en PR #186. No hay PDF de validación, capturas actuales ni release CI verde. |
| Venta | PARTIAL | One-pager y precio propuesto de 9.500 € preparados. No hay métricas del predictor, contrato revisado, cliente confirmado ni resultados comerciales. |

## Regla de salida

No marcar PILOTO ENTREGABLE ni VENDIBLE hasta que:
1. Datos autorizados y compatibles estén recibidos y validados.
2. El modelo tenga métricas OOS frente a persistencia y climatología, con protocolo preregistrado.
3. Las funciones del producto estén implementadas y probadas.
4. Seguridad y restauración se verifiquen en un entorno aislado.
5. Legal esté revisado y aprobado.
6. PDF, capturas, tests y versión exacta queden adjuntos como evidencia.

**NEXT:** obtener del cliente un export histórico autorizado 2025/26 de Formigal-Sarrios con profundidad, meteorología, producción de nieve y pisado; sin ese dataset no puede comenzar el backtest del piloto.
