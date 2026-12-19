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


## DATA-TO-VALIDATION — producto y admisión de datos (19-12-2026)

| Fuente | Uso comercial | Atribución / condición | Decisión de adquisición |
|---|---|---|---|
| AEMET OpenData 9445L/9451F | Reutilización de información pública permitida bajo el marco AEMET; confirmar condiciones del producto concreto | Citar AEMET, conservar metadatos/fechas y significado técnico; API key vigente | Sin histórico descargado en esta rama; clave API requerida para endpoints |
| MITECO ERHIN GIS | Sí, para la cartografía ERHIN publicada en la página específica | © MITECO; no implica licencia automática sobre mediciones ni IP de terceros en documentos | Inventario GIS separado de mediciones; descarga GIS anterior bloqueada por robots no verificable |
| MITECO ERHIN informes/campañas | Condicional por documento y derechos de terceros | Aviso legal MITECO con atribución; revisar cada documento | No usar ASTER/VAFN como ground truth |
| CHE-SAIH N003/N004 | No acreditado para el export concreto | Requerir permiso escrito, QC, unidades, atribución y redistribución | Sin serie bruta histórica recibida |
| ERA5-Land | Sí, con licencia Copernicus y términos CDS | Citar catálogo CDS y atribuir Copernicus Climate Change Service | Reanálisis meteorológico, covariable; no observación de nieve |
| CERRA | Condicional a términos del producto CDS concreto; Copernicus permite reutilización con atribución | Citar el producto y Copernicus | Reanálisis, covariable; no ground truth |
| Copernicus CLMS | Sí, sujeto a política abierta y términos del producto | Atribuir Copernicus y producto/versión/año; preservar QA y resolución | Producto satelital/modelado; no medición de pista |
| Aramón | No, hasta permiso escrito de uso comercial | Licencia contractual y alcance de almacenamiento/derivados/display | Excluido |

Referencias oficiales: https://www.aemet.es/es/datos_abiertos/AEMET_OpenData ; https://www.miteco.gob.es/es/cartografia-y-sig/ide/descargas/agua/programa-erhin.html ; https://www.saihebro.com/datos/graficas ; https://ewds.climate.copernicus.eu/licences/licence-to-use-copernicus-products ; https://land.copernicus.eu/en/products/snow .


## Aclaraciones de acceso verificadas en fuentes oficiales (19-12-2026)

- **CHE-SAIH:** el portal permite seleccionar series de 15 minutos de los últimos 365 días; para datos anteriores indica que deben solicitarse. CHE informa que las descargas históricas personalizadas requieren registro gratuito. Los datos de telecontrol en tiempo real se transmiten cada 15 minutos, pero son provisionales y no deben utilizarse como dato oficial hasta su revisión/validación por Hidrología. Esto no resuelve por sí solo la licencia comercial de la exportación concreta: mantener el gate de permiso/condiciones. Referencias: https://www.saihebro.com/datos/graficas ; https://www.saihebro.com/info/datos-provisionales-ebro ; https://www.chebro.es/eu/web/guest/preguntas-frecuentes
- **CERRA:** reanálisis europeo de aproximadamente 5,5 km; la cobertura de catálogo descrita por Copernicus para CERRA llega hasta el 30-06-2021. No cubre las temporadas 2023-2026 del piloto. Referencia: https://climate.copernicus.eu/copernicus-regional-reanalysis-europe-cerra
- **CLMS:** el portal confirma uso comercial permitido y redistribución, con atribución. El producto SWE del hemisferio norte tiene resolución de 5 km; es demasiado grueso para validar espesor por pista. Referencias: https://land.copernicus.eu/en/faq ; https://land.copernicus.eu/en/products/snow


## ERHIN — artículo y agregados publicados (separado de datos brutos)

- Artículo: Navarro-Serrano, F. y López-Moreno, J.I. (2017), DOI 10.18172/cig.3042.
- La política editorial de Cuadernos de Investigación Geográfica declara licencia CC BY 4.0 para los artículos publicados: https://publicaciones.unirioja.es/ojs/index.php/cig/es/about
- Se permite reutilizar comercialmente el contenido del artículo bajo CC BY 4.0, con atribución a autores, revista y DOI.
- El fichero data/erhin_published_annual_accumulation_2008_2013.json contiene agregados anuales publicados/transcritos de 10 telenivómetros para 2008–2013. No contiene telemetría bruta de 15 minutos ni series diarias originales.
- Esta licencia se aplica al contenido del artículo y a los agregados publicados que se reproducen de él; no se extiende automáticamente a los datos brutos de ERHIN, exportaciones CHE-SAIH, GML, otros informes o productos ASTER/VAFN.
- CERRA: la licencia y atribución del producto exacto utilizado en el experimento deben conservarse con el artefacto de descarga. En este corte el SHA del ZIP de resultados está registrado, pero no se afirma que ese ZIP sea una copia de los datos CERRA brutos ni que exista una autorización comercial independiente para cualquier redistribución.

