# NIEVE — data room del piloto

**Estado a 19-12-2026: BLOCKED — MVP comercial no acreditado.**  
Repositorio: `aramonnieve/NIEVE` · Rama: `valuation-up-20261219`  
Ámbito previsto: Formigal y Panticosa. Producción y `main` quedan fuera de alcance.

## Resumen ejecutivo

NIEVE dispone de una base de software, adaptadores, catálogo de fuentes, UI, exportaciones y especificaciones del modelo. Eso permite continuar un piloto técnico. No demuestra todavía un servicio meteorológico-nivológico local, continuo, validado ni disponible con SLA.

El README del repositorio identifica expresamente que:
- AEMET/SAIH no tienen todos los feeds y credenciales configurados.
- La descarga ECMWF Open Data no equivale a persistencia de forecast ni a consumo por el motor.
- El motor de nieve continúa experimental y sin backtest independiente suficiente de espesor, SWE y ROS.
- La rama de valoración no debe confundirse con la release desplegada ni con una versión comercialmente autorizada.
- El uso de datos del operador Aramón requiere autorización escrita; su información operativa queda excluida.

## Evidencia revisada

| Elemento | Evidencia | Estado |
|---|---|---|
| Repositorio y permisos | GitHub API: repositorio privado `aramonnieve/NIEVE`, permisos admin/push para la cuenta conectada | VERIFICADO |
| Rama objetivo | `valuation-up-20261219` aparece en búsqueda de ramas | VERIFICADO |
| Catálogo de fuentes | `data/SOURCES_REGISTRY.json` y `data/SOURCES_REGISTRY.yaml` | EXISTE; no implica ingesta |
| Contrato de validación | `docs/PREDICTIVE_MODEL_CALIBRATION.md` y `docs/agent/SCIENTIFIC_GATE_STATUS_2026-12-15.md` | ESPECIFICADO; gates científicos pendientes |
| AEMET | Adaptadores presentes; clave del propietario requerida; el README indica feed no configurado | PARCIAL / NO LIVE ACREDITADO |
| SAIH N014 | Fuente identificada; condiciones y feed no acreditados | NO VERIFICADO |
| ECMWF AIFS / ENS | Adaptador y probes GRIB documentados; el módulo declara que no alimenta el motor | DESCARGA PARCIAL; NO INTEGRADO EN MOTOR |
| NOAA GFS | No se ha acreditado adquisición, persistencia y comparación en este chequeo | NO VERIFICADO |
| CLMS SCE / GFSC | Productos identificados; ingesta raster no acreditada en el checkpoint científico | NO INTEGRADO ACREDITADO |
| Sentinel-1/2/3 | Sentinel-2 tiene pruebas limitadas descritas; los demás no se acreditan como flujo operativo completo | PARCIAL / NO VERIFICADO |
| NSIDC AMSR2 SWE | Fuente identificada, sin serie local independiente acreditada | NO VERIFICADO |
| ERA5-Land / CERRA | Fuentes descritas; series de referencia local no descargadas en el checkpoint | NO INTEGRADO |
| BPA | Adaptador/ruta presente; feed diario operativo y persistencia no acreditados aquí | NO VERIFICADO |
| Backtest independiente | Dataset coincidente y suficiente no disponible | PENDIENTE |
| ZIP comercial | No se ha generado ni inspeccionado un artefacto en esta ejecución | PENDIENTE |
| CI de la rama | Hay una ejecución de workflow observada en fallo; no hay evidencia aquí de CI verde de HEAD | BLOQUEADO |

## Arquitectura objetivo

1. **Observación:** AEMET 9445L y 9451F; SAIH N014 solo tras confirmar acceso, semántica y reutilización.
2. **Forecast:** ECMWF AIFS con ciclo, paso, lead y checksum preservados; GFS como contraste si se implementa y valida.
3. **Ensemble:** miembros/percentiles como distribución del forecast, no como observaciones ni muestras independientes.
4. **Satélite:** CLMS/Sentinel con adquisición, QA, CRS, resolución, nubes/sombras y timestamp. FSC no es espesor ni SWE.
5. **Histórico:** ERA5-Land/CERRA como reanálisis, nunca como observación actual.
6. **Producto:** cada variable muestra fuente, tipo, hora válida UTC, hora de descarga, calidad, licencia y frescura. Ausencias se expresan como null con motivo.

## Límites operativos

No existe una garantía técnicamente defendible de “tiempo real permanente, siempre activo, totalmente gratuito y fiable” cuando se depende de servicios públicos externos. Sus endpoints, cuotas, ciclos, mantenimiento y disponibilidad están fuera del control de NIEVE. GitHub Actions Free también tiene límites mensuales para repositorios privados. El producto debe exponer última actualización, estado stale/unavailable y última captura válida, sin prometer SLA de fuentes gratuitas.

## Gates para cambiar el estado a MVP VENDIBLE

- CI verde en el HEAD exacto de esta rama, incluyendo tests y E2E Chromium desktop/móvil.
- AEMET y SAIH con datos reales recuperados, normalizados y con derechos de uso documentados.
- AIFS y ENS persistidos y consumidos por el motor; GFS separado como segunda opinión.
- CLMS/Sentinel con escenas/raster reales y QA; no presentar cobertura como espesor.
- Demo reproducible de ambas estaciones sin datos sintéticos confundidos con live.
- Backtest independiente temporal con baseline; métricas solo para variables y horizontes que tengan verdad de referencia.
- ZIP comercial generado por allowlist, extraído e inspeccionado; grep de exclusiones con cero coincidencias.
- Data room, propuesta y contrato revisados; sin claims de validación, cobertura o SLA no acreditados.

## Documentos

- [Expediente de valoración y gates para superar 12.500 €](VALUATION_EVIDENCE_AND_VALUE_BRIDGE.md)
- [Oferta de piloto](PILOT_OFFER.md)
- [Guion de demostración](DEMO_SCRIPT.md)
- [Fuentes y derechos](SOURCES_AND_RIGHTS.md)
- [Validación y límites científicos](VALIDATION_AND_LIMITS.md)
- [Riesgos y criterios de aceptación](RISKS_AND_ACCEPTANCE.md)

**Conclusión:** existe base técnica para continuar una evaluación/piloto condicionado. No hay evidencia suficiente para afirmar que el producto cumple ahora el gate comercial de 12.500 € ni para sostener una valoración actual superior a ese importe. El expediente de valoración define los métodos y pruebas que permitirían reconsiderar esa conclusión; no sustituye la evidencia.
