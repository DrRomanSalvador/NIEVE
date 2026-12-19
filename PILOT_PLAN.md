# Plan de ejecución — piloto NIEVE (8–12 semanas)

**Ámbito:** una estación (Formigal-Sarrios, candidata) y temporada histórica 2025/26.  
**Inicio del cómputo:** tras contrato, derechos de uso y recepción de datos.  
**Modo:** sombra, sin conexión a decisiones operativas.

| Semana | Hito | Trabajo | Responsable principal | Salida / puerta |
|---|---|---|---|---|
| 1 | Inicio y gobierno | Confirmar estación/temporada, variables, objetivos, roles, tratamiento de datos y criterios preregistrados | Cliente + proveedor | Acta de alcance y matriz RACI |
| 1–2 | Derechos y fuentes | Revisar autorización del cliente y términos por dataset; excluir fuentes no autorizadas | Cliente (derechos) + proveedor (inventario) | DATA_LICENSES y gate de datos |
| 2–3 | Ingesta y QA | Carga controlada; encoding, unidades, timestamps, huecos, duplicados, rangos, QC y CRS | Proveedor; cliente valida semántica | Informe de calidad y dataset manifest |
| 3–4 | Preparación del benchmark | Definir pares, soporte espacial, splits, persistencia y climatología; congelar holdout | Proveedor + revisor técnico | Protocolo de validación preregistrado |
| 4–7 | Evaluación | Backtest temporal; MAE/RMSE para profundidad; precisión/recall/FPR para ROS si hay etiquetas; comparación idéntica con baselines | Proveedor | Resultados reproducibles o BLOCKED |
| 6–9 | Configuración de producto | Dashboard de estación, procedencia, estados vacíos, exportaciones e historial solo si pasan aceptación | Proveedor; usuario técnico del cliente | Release candidate de piloto |
| 9–10 | Verificación | Tests, revisión de seguridad, accesibilidad, trazabilidad y prueba de restauración del entorno de piloto | Proveedor + responsable TI cliente | EVIDENCE y SECURITY_CERT actualizados |
| 10–12 | Transferencia y cierre | Formación, informe, limitaciones, decisión de continuar/no continuar | Proveedor + cliente | Dashboard, informe, manual y acta |

## Responsables

- **Patrocinador/propietario del piloto (cliente):** por designar; aprueba alcance y criterios.
- **Responsable de datos del cliente:** por designar; garantiza titularidad, licencia, unidades y calidad semántica.
- **Responsable técnico del cliente:** por designar; valida integración y acceso.
- **Responsable NIEVE:** proveedor; implementación, QA, evaluación, documentación y transferencia.
- **Revisión jurídica/privacidad:** asesoría designada por las partes; no cubierta por este documento.

## Dependencias críticas

1. Dataset histórico autorizado de la temporada elegida.
2. Observaciones independientes con timestamp y unidad compatibles.
3. Definición operacional de eventos ROS, si se pretende puntuar ROS.
4. Criterios de aceptación congelados antes del holdout.
5. Entorno separado de producción para datos del cliente.

Si una dependencia no se cumple, el hito afectado se declara BLOCKED; no se reemplaza por datos sintéticos ni por fuentes con derechos no verificados.
