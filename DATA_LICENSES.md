# Registro de licencias y derechos de datos — NIEVE

**Corte:** 2026-12-19. El acceso público a una fuente no implica por sí mismo derecho de reutilización comercial, redistribución o almacenamiento. Cada producto debe superar revisión de licencia, términos, atribución, cuota y cobertura antes de activarse.

| Fuente/producto | Licencia / situación conocida | Cobertura y uso | Estado para piloto |
|---|---|---|---|
| ECMWF Open Data IFS/AIFS/ENS | CC BY 4.0 según documentación registrada en el proyecto; exige atribución y disclaimer | Forecast meteorológico GRIB; ciclos y variables concretos; no es observación nivológica ni profundidad medida | **Candidato**; persistencia/adaptador en producción incompletos según README |
| MITECO cartografía ERHIN | Página de cartografía permite reutilización gratuita con atribución; excluir derechos de terceros | Inventario cartográfico nacional; no contiene por sí mismo observaciones | **Candidato para cartografía**, no para series |
| MITECO informes ERHIN / ASTER-VAFN | Aviso de reutilización con cita, sujeto a derechos de terceros; ASTER/VAFN es salida modelada | Informes regionales/cuenca; no ground truth de pista | **Condicional**; documentos adquiridos no extraídos a series |
| AEMET OpenData | Marco de reutilización de información pública; preservar significado técnico y atribuir AEMET; verificar condiciones de producto/endpoints | Observaciones puntuales de estación; acceso API requiere clave; cobertura temporal limitada por endpoint | **Condicional**; no configurado en producción |
| Copernicus Sentinel | Datos Sentinel de uso abierto con atribución conforme a licencia aplicable | Cobertura satelital; nubes/sombras y resolución limitan; no mide directamente espesor | **Candidato**; validar producto/metadata y cadena de derechos |
| Copernicus CLMS | Política de datos abiertos/producto y atribución; comprobar términos específicos | FSC/GFSC/SWE en resoluciones regionales; producto derivado, no observación de campo | **Condicional** por producto |
| Copernicus ERA5-Land | Licencia Copernicus y términos CDS; atribución requerida | Reanálisis horario, rejilla aproximada 9 km; modelado | **Candidato**; descarga/credenciales pendientes |
| Météo-France Open Data | Etalab Open Licence 2.0 según registro del proyecto; atribución requerida | Producto concreto debe verificarse y descargarse | **Candidato**; no integrado |
| Open-Meteo gratuito | Condición de uso no comercial indicada en documentación del proyecto | Endpoint gratuito | **NO APTO para piloto comercial** |
| Open-Meteo comercial | Requiere plan comercial y endpoint/clave autorizados | Solo tras verificar suscripción y condiciones | **NO CONFIGURADO / no activar** |
| Parte oficial Aramón | Derechos de reutilización comercial no confirmados | No copiar, almacenar ni redistribuir sin autorización escrita | **EXCLUIDO hasta autorización** |
| Datos históricos del operador | Titularidad/licencia y alcance contractual a acordar por escrito | Una estación/sector, una temporada; tratamiento limitado al piloto | **PENDIENTE DE RECEPCIÓN Y AUTORIZACIÓN** |
| Datos SAIH/CHE | Condiciones específicas de reutilización no verificadas en el registro | Series de estación; resúmenes no equivalen a datos brutos completos | **NO APTO hasta verificación** |

## Reglas
- Conservar fuente, URL, versión, fecha de adquisición, fecha válida, licencia, atribución, checksum, transformación y limitaciones.
- No publicar datos del cliente ni entregarlos a terceros sin autorización contractual.
- No activar Open-Meteo comercial sin prueba del plan/clave. No exponer claves al cliente ni al navegador.
- No utilizar el parte de Aramón sin autorización comercial escrita.
- Resolver licencias de cada capa y mosaico cartográfico por separado.
- Este documento es un inventario técnico, no asesoramiento jurídico ni una opinión legal definitiva.


## LIVE-ARAMON — revisión específica de reutilización comercial (19-12-2026)

- **AEMET:** la nota legal general permite reutilización comercial de los documentos sujetos a ella, exige citar a AEMET, conservar metadatos/fechas y no sugerir patrocinio. Productos con condiciones adicionales requieren revisión propia. Fuente: https://www.aemet.es/es/nota_legal
- **Open-Meteo Free API:** solo uso no comercial. Bloqueado para este piloto. El plan comercial requiere suscripción y clave. Fuentes: https://open-meteo.com/en/terms y https://open-meteo.com/en/pricing
- **ECMWF Open Data:** subset público bajo CC BY 4.0; comercial permitido con atribución y disclaimer. La licencia del dato no acredita que el adaptador/persistencia esté operativo. Fuentes: https://www.ecmwf.int/en/forecasts/datasets/open-data y https://apps.ecmwf.int/datasets/licences/general/
- **Sentinel:** reutilización comercial abierta con atribución según aviso legal; no implica licencia para cualquier otro contenido del portal CDSE. Fuente: https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice
- **Aramón:** el acceso público a parte, pistas, remontes, mapa o webcams no acredita reutilización comercial. No ingerir ni redistribuir hasta permiso escrito. Fuente: https://www.aramon.com/transparencia-compliance.html
- **MITECO ERHIN GIS:** reutilización con atribución confirmada para datasets cartográficos especificados; series de campaña/telemetría se revisan por producto.
- **CHE-SAIH:** históricos a solicitud; no se ha acreditado en esta revisión una licencia comercial/redistribución para la exportación concreta.

La tabla operativa con refresh, cobertura y fallback está en `SOURCES.md`. La revisión no constituye asesoramiento jurídico ni sustituye confirmación del proveedor para cada dataset concreto.


## Segunda revisión de derechos y decisión para build comercial — 19-12-2026

| Fuente | Clasificación | Fundamento y condición operativa |
|---|---|---|
| AEMET OpenData | OK_COMMERCIAL (marco general) | La nota legal permite reutilización comercial de documentos sujetos a ella, con atribución, integridad semántica y metadatos. Excluir productos sujetos a condiciones adicionales hasta revisarlos. https://www.aemet.es/es/nota_legal |
| ECMWF Open Data IFS/AIFS | OK_COMMERCIAL (subset abierto aplicable) | CC BY 4.0 + términos ECMWF; atribución completa, fuente, licencia, modificaciones y disclaimer. No confundir licencia con integración funcional. https://www.ecmwf.int/en/forecasts/datasets/open-data y https://apps.ecmwf.int/datasets/licences/general/ |
| Copernicus CLMS | OK_COMMERCIAL (política general) | CLMS confirma uso para cualquier propósito, incluido comercial, con atribución de fuente y declaración de modificaciones/no endorsement. Ficha, DOI, versión y QA de cada producto deben acompañar el dato. https://land.copernicus.eu/en/data-policy |
| Sentinel-1/2 | OK_COMMERCIAL (datos Sentinel aplicables) | Aplicar aviso legal Sentinel y atribución; no extender esta conclusión a contenido de portales o terceros ni a productos derivados con condiciones distintas. |
| ERA5-Land/CERRA | OK_COMMERCIAL (producto Copernicus aplicable) | Reanálisis histórico con atribución y metadatos de versión; nunca observación actual ni ground truth local. |
| MITECO ERHIN GIS | OK_COMMERCIAL (datasets cartográficos especificados) | Atribución MITECO. No extiende derechos a series de campo, telemetría ni documentos con derechos de terceros. |
| ERHIN series de campo | CONDITIONAL | Revisar fichero/serie, procedencia, condiciones de reutilización y licencia del producto exacto. |
| CHE-SAIH histórico | CONDITIONAL | No redistribuir ni integrar comercialmente hasta disponer de términos del export/serie concreta. |
| Aramón | BLOCKED | No extracción, ingestión, caché ni redistribución. Solo enlace externo hasta autorización escrita. |
| Open-Meteo Free API | BLOCKED | Términos restringen Free API a uso no comercial; excluido del build comercial. https://open-meteo.com/en/terms |
| Open-Meteo de pago | BLOCKED por presupuesto | No hay plan/clave; no contratar ni consumir con presupuesto 0,00 €. |

**Aclaración técnica:** en el SHA desplegado, el README registra que la previsión servida usa Open-Meteo público. La PR #191 intenta cerrar ese camino en modo comercial, pero está cerrada sin merge y sus checks no terminaron PASS. Por tanto, la política comercial queda definida, pero la exclusión a nivel de código del build comercial no está certificada en `main`. No presentar el despliegue actual como build comercial autorizado.

La licencia general de CLMS es abierta para uso comercial, pero no se ha descargado ni validado aquí un raster CLMS concreto; estado técnico sigue NOT_LIVE.
