# Auditoría de datos públicos para validación — 19-12-2026

## Dictamen

**PUBLIC_DATA_AUDIT_COMPLETE / SCIENTIFIC_VALIDATION_BLOCKED.** Se han identificado fuentes públicas adicionales y se han contrastado sus condiciones de acceso y su semántica. Este documento no afirma que se hayan descargado ni integrado series históricas que requieren credenciales, solicitud al organismo o extracción de archivos no verificada. No se fabrican observaciones ni métricas.

La validación de profundidad/SWE exige observaciones independientes con timestamp, unidad, QC, coordenadas/cota, instrumento y derechos de reutilización. Los reanálisis y productos satelitales pueden aportar forzantes o contexto, pero no se convierten en verdad-terreno.

## Fuentes públicas contrastadas

| Fuente | Datos públicos constatados | Utilidad válida | Estado de acceso e integración |
|---|---|---|---|
| AEMET Formigal-Sarrios (9445L) | Página oficial publica observaciones horarias de los últimos días y resúmenes diarios de los últimos 7 días; estación a 1800 m, 42.7625, -0.3927778. | Observación meteorológica puntual y control de estado reciente; no histórico multitemporada ni profundidad de pista. | Acceso web público constatado; el feed de últimos días no se incorpora como histórico. Histórico climatológico API requiere clave; sus endpoints diarios no equivalen a espesor/SWE. |
| AEMET OpenData | API REST reutilizable; catálogo oficial y acceso programable. | Meteorología histórica por estación si el inventario y los campos disponibles lo permiten. | Requiere API key para REST; no se ha proporcionado ni creado clave. No afirmar descarga. |
| AEMET Panticosa-Petrosos / PanticosaIa | AEMET identifica estación automática de alta montaña Panticosa-Petrosos (1850 m); README también registra sensor PanticosaIa en el inventario AEMET. | Meteorología puntual de alta montaña; posible serie de nieve solo si el endpoint/variable la ofrece. | No se ha descargado serie histórica bruta; verificar IDs y variables con inventario oficial. |
| MITECO ERHIN | Red oficial de 113 pértigas y 11 telenivómetros en Pirineos; campaña de espesor y densidad al menos una vez por temporada; los telenivómetros registran temperatura, precipitación y densidad. Hay cartografía SHP/GML libre con atribución y documentación/informes públicos; histórico de resultados desde finales de los 80 según MITECO. | Mejor fuente pública candidata para observación nival independiente, una vez obtenidos los ficheros/series concretos con soporte y metadatos. | Cartografía de inventario y documentación son públicas; no equivalen a la serie temporal bruta. Descargas/series de sensores no quedan acreditadas por la página de inventario. La extracción de datos numéricos históricos debe verificarse por recurso. |
| CHE-SAIH Ebro | Portal ofrece servicio «datos a la carta» para históricos; el sistema publica estaciones y dispone de variables nivales en determinados telenivómetros. | Potencialmente la fuente principal para series brutas de sensores SAIH, incluyendo estaciones próximas (p.ej. N003/N004 según inventario existente). | Los históricos personalizados se solicitan mediante el servicio; el acceso al histórico gráfico requiere registro gratuito y el archivo público de 15 minutos tiene ventana limitada. No se ha solicitado ni descargado una serie histórica completa. |
| CHE / ERHIN informes | Informes, mapas de permanencia y productos VAFN por subcuenca publicados. | Contexto regional y contraste de coherencia hidrológica. | VAFN/ASTER son productos modelados/estimados y agregados; no usarlos como ground truth de profundidad por pista ni como observación independiente del modelo. |
| ERA5-Land | Reanálisis horario, rejilla 0,1° (~9–11 km), con snow depth en m de equivalente en agua y variables meteorológicas. | Forzantes históricas regionales y baseline exploratorio; posible acceso directo vía Copernicus CDS. | Reanálisis modelado; celda gruesa, limitación orográfica. No usar como verdad-terreno. Si se usa Open-Meteo free-hosted API, sus términos son no comerciales; para uso comercial, acceso comercial o descarga directa con licencia propia. |
| CERRA | Reanálisis regional de 5 km, diario, hasta junio de 2021; incluye snowfall, precipitación, temperatura y viento. | Forzantes históricas y baseline meteorológico regional. | No es forecast ni observación; 5 km no resuelve pistas. No confundir hindcast forzado por reanálisis con skill de predicción operativa. |
| Copernicus CLMS Fractional Snow Cover / Wet-Dry Snow | Productos satelitales de cobertura y estado superficial; FSC 20 m en productos específicos y otros productos de 60 m. | Verificación de presencia/cobertura de nieve en píxeles válidos, con QA de nubes, sombras, geometría y versión. | No miden espesor, densidad ni SWE. Las escenas/tiles deben descargarse, validar cobertura y auditar licencia por producto antes de activarlas. |
| Copernicus CLMS SWE Northern Hemisphere V2 | SWE diario, 5 km, desde 2024, con varianza. | Contexto regional únicamente. | La documentación del producto excluye zonas montañosas por limitaciones de resolución/variabilidad y el algoritmo asimila observaciones in situ; no es elegible para validar Formigal/Panticosa ni como truth independiente. |
| Archivo público de partes Aramón | PDF históricos con espesores por sector, meteorología por cota y estados de pistas/ remontes. | Posible extracción de etiquetas sectoriales y estados operativos para investigación interna, si se autoriza. | Acceso público no acredita derechos de extracción masiva, redistribución o uso comercial. Excluido del conjunto comercial hasta autorización escrita. |

## Evidencia web oficial

- AEMET OpenData: https://www.aemet.es/es/datos_abiertos/AEMET_OpenData
- AEMET Formigal-Sarrios, últimos datos: https://www.aemet.es/es/eltiempo/observacion/ultimosdatos_3129_datos-horarios.csv?l=9445L&w=1
- AEMET estación Formigal-Sarrios, resumen diario: https://www.aemet.es/es/eltiempo/observacion/ultimosdatos_espana_resumenes-diarios-anteriores.csv?l=9445L&w=2
- AEMET estaciones automáticas de alta montaña: https://www.aemet.es/es/noticias/2021/11/nueva_estacion_automatica_astun_laraca
- MITECO ERHIN cartografía, descargas y licencia: https://www.miteco.gob.es/es/cartografia-y-sig/ide/descargas/agua/programa-erhin.html
- MITECO campañas, red y metodología: https://www.miteco.gob.es/es/agua/temas/evaluacion-de-los-recursos-hidricos/erhin/medicion-seguimiento-manto-nival.html
- MITECO publicaciones ERHIN: https://www.miteco.gob.es/es/agua/publicaciones/erhin_publicaciones_documentacion.html
- CHE SAIH «datos a la carta»: https://saihebro.es/datos/
- CHE históricos: https://portal.chebro.es/datos-historicos
- ERA5-Land documentación: https://confluence.ecmwf.int/spaces/CKB/pages/140385202/ERA5-Land+data+documentation

## Qué puede entrar en un backtest

1. **Target de profundidad/SWE:** solo mediciones ERHIN/SAIH/AEMET de nieve con valores brutos, fechas, QC, instrumento, unidades, coordenadas y licencia. No interpolar ni convertir un dato de estación en observación de pista.
2. **Forzantes meteorológicos:** AEMET observado y reanálisis ERA5-Land/CERRA, siempre identificando el tipo de dato. Un backtest con reanálisis evalúa reconstrucción histórica condicionada, no forecast skill.
3. **Target de cobertura:** Sentinel/CLMS FSC puede evaluar cobertura binaria/fraccional a la resolución nativa con QA y máscara. No evalúa espesor ni SWE.
4. **Contexto hidrológico:** VAFN CHE/ERHIN y SWE regional solo como variable contextual o contraste agregado, nunca como verdad-terreno local.
5. **Estados de pistas:** archivo Aramón solo tras autorización y con granularidad sectorial declarada.

## Bloqueos de adquisición pendientes

- **CHE/SAIH:** solicitar a CHE exportación CSV/NetCDF de N003 Bachimaña, N004 y otros telenivómetros pertinentes, con periodo completo disponible, frecuencia original, variables, QC, metadatos instrumentales y condiciones de reutilización comercial. No crear cuenta ni enviar solicitudes en nombre del propietario.
- **AEMET:** obtener clave autorizada y consultar inventario de estaciones; descargar histórico meteorológico y comprobar disponibilidad real de variables nivales en 9445L y estación Panticosa. No asumir que el API climatológico contiene espesor/SWE.
- **MITECO ERHIN:** descargar SHP/GML del inventario y las campañas numéricas históricas disponibles; registrar SHA-256, CRS, fechas, unidades, coordenadas y atribución. Si el recurso no entrega serie numérica, dejarlo como inventario/contexto.
- **Copernicus:** descargar ERA5-Land/CERRA directamente bajo sus licencias para el entorno comercial o acreditar sus términos; descargar escenas FSC con máscaras QA. No usar CLMS SWE V2 en el dominio montañoso.
- **Aramón:** no extraer masivamente ni redistribuir partes hasta obtener permiso.

## Criterios de validación y venta

- Separar Formigal y Panticosa; separar profundidad, SWE, cobertura y ROS.
- Comparar modelo y baselines en exactamente los mismos timestamps/casos; validación temporal bloqueada y holdout externo sellado.
- Reportar N, cobertura, missingness, bias, MAE, RMSE, skill, intervalos y resultados por cota/estación solo con N suficiente.
- ROS requiere definición de evento y etiquetas observadas verificadas; si no existen, ROS = NOT EVALUABLE.
- No usar datos sintéticos, reanálisis, VAFN o satélite como sustituto silencioso de observaciones de profundidad.
- No declarar CALIBRATED, VALIDATED_FOR_SCOPE ni producto predictivo vendible hasta superar gates con datos reales y derechos comerciales.
- Mientras falten esas series, la oferta comercial admisible es un servicio de integración/adquisición y evaluación por hitos, no la venta de un predictor validado.

## Estado de esta auditoría

- Fuentes oficiales identificadas y semántica revisada: **PASS**.
- Descarga y checksum de nuevas series brutas independientes: **NOT DONE / ACCESS REQUIRED**.
- Integración de nuevos datos observacionales en base de datos de producción: **NOT DONE**.
- Backtest independiente de espesor/SWE/ROS: **BLOCKED**.
- Validación científica del predictor: **BLOCKED**.
- Autorización de redistribución comercial de datos Aramón: **NOT ESTABLISHED**.
