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


## MULTISOURCE-FREE — clasificación operativa (19-12-2026)

La matriz detallada con variable, cobertura, refresh, fallback y referencias oficiales se mantiene en `SOURCES.md`.

- AEMET: `SOLO_ATRIBUCION`, sujeto a condiciones de cada producto y conservación de metadatos.
- ECMWF Open Data, ERA5-Land y CERRA: `SOLO_ATRIBUCION` (CC BY 4.0 en los productos CDS/ECMWF identificados; citar catálogo/producto y disclaimer).
- Copernicus CLMS: `OK_COMERCIAL` según FAQ oficial del servicio; verificar ficha y metadatos del producto concreto.
- MITECO ERHIN GIS: `SOLO_ATRIBUCION` para el inventario cartográfico identificado. Campañas de espesor/densidad: `BLOQUEADA` hasta acreditar derechos del dataset concreto.
- CHE-SAIH, Aramón: `BLOQUEADA` para ingesta/redistribución comercial mientras no se acrediten términos/permiso del producto concreto. En Aramón, solo enlace.
- Open-Meteo Free: `SOLO_NO_COMERCIAL`; excluido del modo comercial. Open-Meteo Customer: licencia comercial requiere plan de pago; no configurado por presupuesto 0,00 €.

La clasificación es una evaluación de evidencia pública disponible, no un dictamen jurídico. Si no se acredita un derecho de reutilización comercial, el conector debe fallar cerrado.
