# NIEVE — data room actualizado

**Estado a 19-12-2026: BASE OPERATIVA PARCIAL; PREDICTOR COMERCIAL NO VALIDADO.**  
Repositorio: `aramonnieve/NIEVE`  
Main revisado: `fc2d5f4bd2e090f64f6c258de24fcb76187dbc03`  
Despliegue Railway: `b497258a-4b7b-4413-986a-e1ab72f8a773` — `SUCCESS`  
Ámbito: Formigal y Panticosa.

## Resumen ejecutivo

NIEVE dispone de una API de fusión de evidencias desplegada, alertas oficiales AEMET y valores ECMWF persistidos en PostgreSQL. Las fuentes AEMET, SAIH, ERHIN, CNIG MDT05 y Sentinel-2 están representadas en el contrato de fusión.

El último main incorpora además `libexpat1` y una comprobación de Rasterio en la imagen Docker. El build y el despliegue finalizaron correctamente, pero el verificador de ingesta CLMS sigue devolviendo `ImportError: libexpat.so.1` al leer el ráster. Por tanto, CLMS continúa sin activos verificados.

Cuando no existe un proveedor horario aprobado, el sistema declara `prediction_status=UNAVAILABLE` y conserva las evidencias disponibles sin fabricar una predicción.

## Evidencia actual

| Componente | Estado comprobado |
|---|---|
| Servicio Railway | Despliegue `b497258a` SUCCESS; health verifier coincide con main `fc2d5f4` |
| GitHub CI | `fast-ci` y `free-execution-policy` SUCCESS en `fc2d5f4` |
| ECMWF NWP | 33 runs y 2.574 valores persistidos; latest valid 2026-12-24T12:00Z; verificador PostgreSQL SUCCESS |
| Alertas oficiales AEMET | HTTP 200 verificado en smoke test anterior; nueva comprobación del despliegue actual en curso |
| AEMET station inventory | AVAILABLE; IDs 9445L y 9451F coinciden con el inventario oficial |
| AEMET station observations | UNAVAILABLE; página HTML responde HTTP 200 pero ya no presenta filas `<tr>` parseables |
| SAIH | Capa de contexto integrada; estado live PARTIAL, sin evidencia de serie completa |
| ERHIN | Contexto histórico disponible; no equivale a observación actual |
| CNIG MDT05 | UNAVAILABLE / sin producto descargado |
| Sentinel-1/2 | Catálogo descubierto; no asumir que discovery equivale a raster procesado y persistido |
| CLMS SCE/GFSC | UNAVAILABLE; cero activos verificados. El fix `libexpat1` está desplegado, pero la lectura COG sigue fallando |
| Forecast comercial | No configurado; motor no produce predicción en modo comercial |
| Validación científica | Baseline anual ERHIN, no backtest predictivo de snowpack |
| Demanda comercial | No hay contrato, pago o comprador acreditado |

Los detalles, identificadores y enlaces de prueba están en [Production evidence ledger](PRODUCTION_EVIDENCE_2026-12-19.md).

## Valoración

La propuesta de piloto de 12.500 € + IVA es una tarifa propuesta por un servicio de desarrollo y entrega; no es una tasación del código ni una transacción de mercado.

La evidencia disponible todavía no permite sostener una valoración actual superior a 12.500 €. La conclusión y los métodos de valoración admisibles están en [Valuation reassessment](VALUATION_REASSESSMENT_2026-12-19.md).

## Bloqueos prioritarios

1. Resolver por qué la lectura COG sigue requiriendo `libexpat.so.1` aunque el paquete se instala y el import-check de Docker pasa. El verificador de integridad falló de nuevo; no se ha repetido otro despliegue.
2. Sustituir el parser HTML de AEMET por el endpoint oficial OpenData de observación convencional; el inventario confirma los IDs, pero la página HTML ya no expone las filas que espera el parser. La prueba OpenData con la clave del servicio está pendiente de autorización.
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
