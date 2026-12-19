# SOURCES — registro multisource y gate comercial

**Fecha de revisión:** 2026-12-19. **Ámbito:** Formigal y Panticosa.  
**Regla:** la clasificación se aplica al producto/endpoint concreto, no al nombre general del organismo. Un catálogo, un WMS y una serie descargable pueden tener condiciones distintas. La etiqueta comercial no acredita por sí sola cobertura, frecuencia ni calidad.

Estados:
- `OK_COMERCIAL`: existe evidencia oficial suficiente de reutilización comercial del producto identificado, respetando licencia y atribución.
- `SOLO_ATRIBUCION`: reutilización comercial condicionada a atribución/cita y demás términos de la ficha.
- `SOLO_NO_COMERCIAL`: términos explícitos excluyen explotación comercial.
- `BLOQUEADA`: no se ha acreditado derecho, acceso, producto concreto o endpoint; no ingerir en el build comercial.

| Fuente | Variable/producto | Cobertura | Refresh | Licencia/uso comercial | Atribución | Fallback | Estado |
|---|---|---|---|---|---|---|---|
| AEMET OpenData: estaciones 9445L/9451F | Observación actual: temperatura, viento, racha, precipitación, presión/humedad según campo disponible. No asumir espesor nival | Dos estaciones puntuales; no representan cada pista | Página de últimas observaciones horarias; AEMET advierte posibles retrasos | Marco de reutilización AEMET; revisar nota y producto concreto; comercial sujeto a sus condiciones | «Fuente: AEMET» y conservar metadatos/fecha | Otra estación AEMET solo si misma variable/unidad; si no, no disponible | SOLO_ATRIBUCION |
| AEMET predicción de montaña Pirineo Aragonés | Previsión regional diaria, narrativa; no sustituye forecast horario por pista | Pirineo Aragonés | Según boletín publicado; no prometer minutos | Reutilización bajo nota legal y condiciones del producto | Atribución AEMET y fecha de boletín | Último boletín marcado obsoleto; después no disponible | SOLO_ATRIBUCION |
| ECMWF Open Data IFS/AIFS | Forecast NWP; campos y pasos descargados | Grid ECMWF; punto de rejilla más cercano, no observación de pista | Ciclos de modelo (00/06/12/18 UTC según producto); latencia medida en cada ingesta | Datos Open Data CC BY 4.0; sujeto a términos y cuotas/condiciones de mirror | ECMWF, copyright, CC BY 4.0, fuente y disclaimer; conservar ciclo y checksum | AEMET montaña para contexto regional, etiquetado como otro producto | SOLO_ATRIBUCION |
| ERA5-Land (CDS) | Reanálisis histórico terrestre; no forecast ni observación en tiempo real | Rejilla global ~9 km; periodo según dataset | Publicación/actualización del dataset; no continuo | Productos CDS CC BY 4.0 desde 02-07-2025; confirmar ficha específica | Copernicus/C3S y cita de catálogo/dataset | CERRA si variable/periodo compatible; nunca mezclar sin etiquetar | SOLO_ATRIBUCION |
| CERRA / CERRA-Land (CDS) | Reanálisis regional; CERRA-Land time series contiene subset de variables; no se presume nieve/espesor | Europa; producto y rejilla específicos | Dataset retrospectivo; publicación por versión | Ficha CDS muestra CC-BY; confirmar variable y ficha exacta | Copernicus/C3S, cita DOI/ficha | ERA5-Land si mismo parámetro/periodo y etiquetado como reanálisis distinto | SOLO_ATRIBUCION |
| Copernicus CLMS HR-WSI / snow products | FSC/GFSC/SWS/WDS y productos nivales de ficha concreta; cobertura superficial, no espesor de pista | Europa / cobertura del producto; resolución según producto | Según calendario de publicación; no continuo | CLMS confirma uso comercial para sus datos; condiciones de producto y política de atribución | Copernicus Land Monitoring Service y ficha/DOI del producto | Última escena válida marcada stale; si no, no disponible | OK_COMERCIAL |
| MITECO ERHIN GIS | Inventario de pértigas, telenivómetros y subcuencas; geometría, no medición | Red ERHIN española | Inventario publicado; no se ha acreditado refresh periódico | Reutilización del GIS específico requiere respetar licencia/atribución de la ficha. No extrapolar a series de campo | MITECO, nombre de dataset y fecha | Enlace al catálogo; no sustituir medidas por geometría | SOLO_ATRIBUCION |
| MITECO ERHIN campañas (espesor/densidad) | Medidas de campo de espesor y densidad | Sitios/campañas y fechas concretos; no cobertura diaria de pistas | Campañas puntuales | No se ha encontrado licencia/condiciones inequívocas de redistribución comercial para la serie de campo concreta | Citar MITECO si el titular autoriza uso | Ninguno hasta autorización; no interpolar | BLOQUEADA |
| CHE-SAIH Ebro | Series hidrológicas; variables por estación y sensor. No asumir espesor/densidad nival | Cuenca Ebro; series según estación; acceso a históricos puede requerir registro | Sensores/feeds; no publicar frecuencia sin metadata del sensor | Condiciones de uso/redistribución comercial del endpoint/exportación no acreditadas | CHE/SAIH, estación, sensor, timestamp y licencia cuando se autorice | Otra fuente hidrológica con mismos derechos; si no, no disponible | BLOQUEADA |
| Aramón | Estado de pistas/remontes, parte de nieve, webcams | Formigal/Panticosa según publicación | Según operador; no se asume tiempo real | No se ha acreditado permiso de scraping, almacenamiento o redistribución comercial | Enlace al sitio oficial, sin copiar datos | Enlace oficial; estado interno «no disponible» | BLOQUEADA |
| Open-Meteo Free API | Forecast horario servido por endpoint gratuito | Coordenadas y modelos disponibles | Según modelos/endpoint; no prometer minutos | Términos Free: solo uso no comercial. No usar en producto/servicio comercial aunque los datos tengan CC BY 4.0 | CC BY 4.0 no anula la restricción contractual de la API Free | AEMET/ECMWF solo cuando exista adaptador validado y producto compatible | SOLO_NO_COMERCIAL |
| Open-Meteo Customer API | Forecast horario con licencia comercial | Según plan y endpoint | Según plan | Comercial solo con suscripción/licencia vigente; coste incompatible con el presupuesto actual | CC BY 4.0 más condiciones del plan | AEMET/ECMWF | BLOQUEADA (no contratado; 0 €) |

## Decisión de build
1. El build comercial no debe contener ni llamar al endpoint `api.open-meteo.com`; la suscripción de Open-Meteo Customer API tampoco se configura con el presupuesto de 0 €.
2. Los datos de observación AEMET, forecast ECMWF, reanálisis ERA5/CERRA y cobertura CLMS son clases distintas. No se mezclan como si fueran observaciones equivalentes.
3. «Tiempo real» solo se podrá mostrar si la fuente lo define y se mide la latencia real de publicación/ingesta. AEMET horario no equivale a minutos; reanálisis no es tiempo real.
4. Si el proveedor falla: siguiente proveedor solo para la misma variable, unidad, soporte espacial y clase temporal. Si no existe, `null` + «no disponible», nunca cero.
5. Una fuente `BLOQUEADA` o `SOLO_NO_COMERCIAL` no se incluye en el build comercial. Los enlaces a fuentes bloqueadas no autorizan extracción ni redistribución.

## Referencias oficiales
- AEMET OpenData y reutilización: https://opendata.aemet.es/dist/ ; https://www.aemet.es/es/nota_legal
- Open-Meteo Free terms: https://open-meteo.com/en/terms ; pricing/commercial licence: https://open-meteo.com/en/pricing
- Copernicus CDS licence transition to CC BY (2 July 2025): https://forum.ecmwf.int/t/cc-by-licence-to-replace-licence-to-use-copernicus-products-on-02-july-2025/13464
- ERA5-Land citation and attribution: https://confluence.ecmwf.int/pages/viewpage.action?pageId=414581981
- CERRA-Land dataset and CC-BY: https://cds.climate.copernicus.eu/datasets/reanalysis-cerra-land-timeseries
- CLMS commercial use: https://land.copernicus.eu/en/faq/data-use-terms-and-conditions/can-i-use-clms-data-for-commercial-purpose
- ERHIN scope and field methodology: https://www.miteco.gob.es/es/agua/temas/evaluacion-de-los-recursos-hidricos/erhin/info-programa-erhin.html
- CHE SAIH access to historical series: https://chebro.es/es/web/guest/preguntas-frecuentes ; https://www.saihebro.com/usuarios/login
- Aramón: https://www.aramon.com/formigal-panticosa

**Nota:** registro técnico de evidencias públicas, no dictamen jurídico. Cuando la ficha del producto o las condiciones del endpoint no resuelven la explotación comercial, se bloquea.
