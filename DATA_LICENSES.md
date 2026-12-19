# DATA LICENSES — NIEVE

**Corte:** 2026-12-19  
**Regla:** disponibilidad pública no equivale a derecho comercial, de almacenamiento, transformación, redistribución o sublicencia. La clasificación se refiere al producto concreto y a las pruebas registradas; no se extiende automáticamente a todo un proveedor.

| Fuente / producto | Clasificación | Uso comercial y condición | Estado de integración / evidencia |
|---|---|---|---|
| ECMWF Open Data AIFS / IFS / ENS | **OK_COMERCIAL** para el subconjunto Open Data sujeto a CC BY 4.0 | Atribución y disclaimer ECMWF; respetar límites del subconjunto Open Data y licencias de cualquier producto externo. | La licencia no prueba funcionamiento del adaptador. Persistencia NWP en producción no acreditada en baseline; el README describe `NWP_SCHEMA_MISSING`. |
| AEMET OpenData: estaciones 9445L y 9451F | **CONDICIONAL** | Nota legal general permite reutilización comercial de documentos sujetos a ella, con atribución y conservación de metadatos. Verificar endpoint, API key, campos, producto y condiciones adicionales. | PR #188 añadió adaptador/ingesta y UI; CI de ese commit presenta fallos de browser E2E y governance. No hay latencia de publicación medida ni ejecución de producción acreditada aquí. |
| AEMET predicción de montaña 48 h | **CONDICIONAL** | Verificar producto exacto, endpoint, actualización, nota legal aplicable y atribución. No convertir texto regional en observación de pista. | No se acredita cobertura efectiva, latencia ni ingestión live en este baseline. |
| Copernicus CLMS FSC / GFSC / SWE | **CONDICIONAL** | Revisar licencia y metadatos del producto y versión concreta, atribución, resolución, QA, restricciones de distribución y uso de servicios CDSE. | No se acredita descarga live/actual ni integración completa en el predictor. FSC/SWE no equivalen a espesor medido en pista. |
| Copernicus ERA5-Land / CERRA | **CONDICIONAL** | Verificar licencia del producto, versión, atribución y términos CDS. Solo contexto histórico/reanálisis; no observación actual ni forecast live. | No se acredita integración en producción en este baseline. |
| Sentinel-1 / Sentinel-2 | **CONDICIONAL** | El aviso de datos Sentinel permite reutilización abierta bajo sus condiciones; comprobar por separado datos auxiliares, catálogo, mosaicos, procesados y servicios. | No se acredita una cadena live comercial completa. No convertir cobertura/clasificación en espesor. |
| Open-Meteo Free API | **BLOQUEADA** | Condiciones no comerciales. Excluida del build comercial y de cualquier piloto comercial. No llamar al endpoint desde modo comercial. | Debe mantenerse deshabilitada en la ruta comercial. |
| Open-Meteo Customer API / plan comercial | **CONDICIONAL** | Solo tras contrato/suscripción válida, clave autorizada y verificación de los términos aplicables. | No configurado; no activar. |
| Aramón: parte, pistas, remontes, mapa, webcams | **BLOQUEADA** | Sin permiso escrito de extracción, almacenamiento, transformación, redistribución y uso comercial. Enlazar la página oficial sin copiar contenido ni presentarlo como dato propio. | No ingerir. No vender ni redistribuir estados, geometrías, imágenes ni datos del operador. |
| MITECO ERHIN cartografía GIS | **CONDICIONAL** | La reutilización con atribución se ha documentado para datasets cartográficos especificados; comprobar capa, versión, derechos de terceros y licencia de cada descarga. | No extrapolar a telemetría ni series de campo. |
| MITECO ERHIN informes, campañas y telemetría | **BLOQUEADA** para redistribución/uso comercial hasta verificar producto y derechos | Aviso general sujeto a derechos de terceros no acredita automáticamente datos brutos, series, PDFs completos o telemetría. Requiere permiso/licencia del producto concreto. | No usar como ground truth ni integrar series sin cadena de derechos. |
| CHE-SAIH N003/N004 y series | **BLOQUEADA** hasta acreditación escrita de licencia comercial y redistribución | Acceso o agregados públicos no prueban derechos sobre exportaciones brutas, series históricas ni sublicencia a comprador. | No integrar ni redistribuir. |
| Datos históricos aportados por operador/cliente | **CONDICIONAL** | Contrato escrito que defina titularidad, finalidad, validación, conservación, exportación, acceso y sublicencia. | No recibidos para backtest primario en el baseline. |

## Política de build comercial

1. Open-Meteo Free queda excluido de la ruta comercial. El test debe comprobar que no se importa ni se invoca desde esa ruta.
2. Aramón, ERHIN y CHE-SAIH no se ingieren ni redistribuyen sin derechos documentados para el producto exacto.
3. Una URL pública puede mostrarse como enlace externo; no copiar, cachear, descargar, transformar o presentar el contenido como propio sin permiso.
4. ERA5-Land/CERRA son reanálisis históricos; no se etiquetan como observación actual ni forecast operativo.
5. Cada dato debe conservar proveedor, producto, URL, licencia, atribución, timestamp publicado/observado, timestamp de recuperación, soporte espacial, unidad, QC y checksum.
6. Si una licencia no está probada, el estado será `NOT_AUTHORIZED` y el dato no entra en el build comercial.

## Cadena de derechos para comprador

El comprador recibe únicamente el código original cuya titularidad sea acreditada y los artefactos/datos para los que exista permiso de transmisión o sublicencia expresa. Las licencias de terceros no se transfieren por el hecho de vender NIEVE. La entrega debe incluir un inventario por fichero/producto, atribución, términos, versión, checksum, derecho concedido y restricciones.

## Evidencia y límites

Este registro recoge las condiciones descritas en la documentación del proyecto y las páginas de licencia citadas en `SOURCES.md` y `DATA_CONTRACTS.md`. No es dictamen jurídico ni confirmación contractual de proveedores. La clasificación debe revisarse antes de cada entrega comercial.
