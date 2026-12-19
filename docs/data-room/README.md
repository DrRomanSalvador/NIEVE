# NIEVE — data room actualizado

**Estado a 19-12-2026: BASE OPERATIVA PARCIAL; MVP COMERCIAL Y PREDICTOR NO VALIDADOS.**  
Repositorio: `aramonnieve/NIEVE`  
Main revisado: `f5dc0583694cb7bf975a8a83687312867d4404cd`  
Despliegue Railway: `afc471f0-e5d8-4cd5-b06f-0be2889b1d64` — `SUCCESS`  
Ámbito: Formigal y Panticosa.

## Resumen ejecutivo

NIEVE ya no es únicamente un conjunto de adaptadores y documentos: dispone de una API de fusión de evidencias desplegada, respuestas para ambos dominios, alertas oficiales AEMET y valores ECMWF persistidos en PostgreSQL. Las fuentes AEMET, SAIH, ERHIN, CNIG MDT05 y Sentinel-2 están representadas en el contrato de fusión.

Eso acredita un incremento técnico real. No acredita todavía un forecast de nieve comercialmente utilizable: cuando no existe un proveedor horario aprobado, el sistema devuelve `prediction_status=UNAVAILABLE` y conserva las evidencias disponibles sin fabricar una predicción.

## Evidencia actual

| Componente | Estado comprobado |
|---|---|
| Servicio Railway | Despliegue `afc471f0` SUCCESS; build SHA coincide con main `f5dc058` |
| API Formigal / Panticosa | HTTP 200 para ambos dominios |
| Alertas oficiales AEMET | HTTP 200; contrato CAP verificado |
| ECMWF NWP | 33 runs y 2.574 valores persistidos; latest valid 2026-12-24T12:00Z |
| AEMET mountain forecast / bulletin | ONLINE |
| AEMET station observations / daily history | UNAVAILABLE; sin snapshot persistido |
| SAIH | Capa de contexto integrada; estado live PARTIAL, sin evidencia de serie completa |
| ERHIN | Contexto histórico disponible; no equivale a observación actual |
| CNIG MDT05 | UNAVAILABLE / sin producto descargado |
| Sentinel-1/2 | Catálogo descubierto; no asumir que discovery equivale a raster procesado y persistido |
| CLMS SCE/GFSC | UNAVAILABLE; cero activos verificados por falta de `libexpat.so.1` en la imagen runtime |
| Forecast comercial | No configurado; motor no produce predicción en modo comercial |
| Validación científica | Baseline anual ERHIN, no backtest predictivo de snowpack |
| Demanda comercial | No hay contrato, pago o comprador acreditado |

Los detalles, identificadores y enlaces de prueba están en [Production evidence ledger](PRODUCTION_EVIDENCE_2026-12-19.md).

## Valoración

La propuesta de piloto de 12.500 € + IVA es una tarifa propuesta por un servicio de desarrollo y entrega; no es una tasación del código ni una transacción de mercado.

La evidencia disponible todavía no permite sostener una valoración actual superior a 12.500 €. La conclusión y los métodos de valoración admisibles están en [Valuation reassessment](VALUATION_REASSESSMENT_2026-12-19.md).

## Bloqueos prioritarios

1. Corregir la imagen Docker con `libexpat1` y verificar la lectura COG con `rasterio`. La PR #227 está abierta y tiene un verificador Railway condicionado a su despliegue.
2. Recuperar observaciones horarias AEMET mediante un parser compatible con la respuesta actual o el endpoint oficial OpenData; los identificadores actuales responden sin filas parseables.
3. Obtener una fuente horaria comercial aprobada y activar un forecast que pueda validarse.
4. Adquirir y persistir CLMS/Sentinel con checksums y QA.
5. Completar MDT05 y la cobertura espacial de ambos dominios.
6. Confirmar derechos y datos live SAIH; mantener ERHIN como histórico hasta disponer de coordenadas y semántica compatibles.
7. Validar el modelo con observaciones independientes, baselines y resultados fuera de muestra.
8. Generar ZIP comercial reproducible, SBOM, auditoría de licencias y aceptación por un tercero.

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
