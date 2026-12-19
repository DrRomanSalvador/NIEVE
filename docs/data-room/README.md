# NIEVE — data room actualizado

**Estado a 19-12-2026: BASE OPERATIVA PARCIAL; PREDICTOR COMERCIAL NO VALIDADO.**  
Repositorio: `aramonnieve/NIEVE`  
Main revisado: `835196dd8d329a4553c5d7ca74650b5af6e8c8fb`  
Despliegue Railway: `c8983895-68af-4b42-ace8-95fa85cd272d` — `SUCCESS`  
Ámbito: Formigal y Panticosa.

## Resumen ejecutivo

NIEVE dispone de una API de fusión de evidencias desplegada, alertas oficiales AEMET, observaciones horarias AEMET para las dos estaciones de referencia y valores ECMWF persistidos en PostgreSQL. Las fuentes AEMET, SAIH, ERHIN, CNIG MDT05 y Sentinel-2 están representadas en el contrato de fusión.

El adaptador horario AEMET se ha migrado al endpoint oficial OpenData. Railway ha verificado observaciones para Formigal-Sarrios (`9445L`) y Panticosa-Petrosos (`9451F`), con timestamps válidos y antigüedad máxima de 12 horas.

Esto aumenta la cobertura observacional real. No convierte el sistema en un forecast validado: cuando no existe un proveedor horario comercial aprobado, NIEVE declara `prediction_status=UNAVAILABLE` y no fabrica una predicción.

## Evidencia actual

| Componente | Estado comprobado |
|---|---|
| Servicio Railway | Despliegue `c8983895` SUCCESS; commit `835196dd` |
| GitHub CI | `fast-ci` y `free-execution-policy` SUCCESS en `835196dd` |
| AEMET hourly observations | VERIFIED para ambas estaciones; freshness VERIFIED, máximo 12 h |
| ECMWF NWP | 33 runs y 2.574 valores persistidos en la última verificación completada |
| Alertas oficiales AEMET | HTTP 200 verificado en despliegue anterior; comprobación del despliegue actual en curso |
| SAIH | Capa de contexto integrada; estado live PARTIAL, sin evidencia de serie completa |
| ERHIN | Contexto histórico disponible; no equivale a observación actual |
| CNIG MDT05 | UNAVAILABLE / sin producto descargado |
| Sentinel-1/2 | Catálogo descubierto; no asumir que discovery equivale a raster procesado y persistido |
| CLMS SCE/GFSC | No hay todavía un activo ráster y checksum verificados; comprobación posterior al fix en curso |
| Forecast comercial | No configurado; motor no produce predicción en modo comercial |
| Validación científica | Baseline anual ERHIN, no backtest predictivo de snowpack |
| Demanda comercial | No hay contrato, pago o comprador acreditado |

Los detalles, identificadores y enlaces de prueba están en [Production evidence ledger](PRODUCTION_EVIDENCE_2026-12-19.md).

## Valoración

La propuesta de piloto de 12.500 € + IVA es una tarifa propuesta por un servicio de desarrollo y entrega; no es una tasación del código ni una transacción de mercado.

La evidencia disponible todavía no permite sostener una valoración actual superior a 12.500 €. La conclusión y los métodos de valoración admisibles están en [Valuation reassessment](VALUATION_REASSESSMENT_2026-12-19.md).

## Bloqueos prioritarios

1. Completar la adquisición y persistencia CLMS: el fix de Expat se desplegó, pero la verificación posterior no ha acreditado todavía activos y checksums.
2. Obtener una fuente horaria comercial aprobada y activar un forecast que pueda validarse.
3. Completar MDT05 y la cobertura espacial de ambos dominios.
4. Confirmar derechos y datos live SAIH; mantener ERHIN como histórico hasta disponer de coordenadas y semántica compatibles.
5. Acreditar descarga, procesamiento y persistencia de Sentinel-2, no solo descubrimiento de catálogo.
6. Validar el modelo con observaciones independientes, baselines y resultados fuera de muestra.
7. Generar ZIP comercial reproducible, SBOM, auditoría de licencias y aceptación por un tercero.

## Documentos

- [Production evidence ledger — 19-12-2026](PRODUCTION_EVIDENCE_2026-12-19.md)
- [Valuation reassessment — 19-12-2026](VALUATION_REASSESSMENT_2026-12-19.md)
- [Expediente de valoración anterior](VALUATION_EVIDENCE_AND_VALUE_BRIDGE.md)
- [Oferta de piloto](PILOT_OFFER.md)
- [Guion de demostración](DEMO_SCRIPT.md)
- [Fuentes y derechos](SOURCES_AND_RIGHTS.md)
- [Validación y límites científicos](VALIDATION_AND_LIMITS.md)
- [Riesgos y criterios de aceptación](RISKS_AND_ACCEPTANCE.md)

**Regla de publicación:** una capa presente en la respuesta no se describe como LIVE salvo que tenga adquisición real, persistencia, frescura, QC y derechos acreditados. Valores NWP persistidos no se describen como entradas del modelo hasta que exista asimilación probada.
