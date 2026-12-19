# SOURCES — NIEVE / Formigal + Panticosa

Fecha de revisión: 19-12-2026. Estados jurídicos aplicados al producto/dataset indicado, no al mero acceso a una página web. OK_COMERCIAL significa que la política publicada permite uso comercial bajo sus condiciones; no certifica que el conector esté implementado, que exista cobertura local o que se haya medido su latencia.

| Fuente | Variable / producto | Cobertura | Refresh | Licencia y uso comercial | Atribución obligatoria | Fallback | Estado |
|---|---|---|---|---|---|---|---|
| AEMET estaciones 9445L Formigal-Sarrios y 9451F Panticosa-Petrosos | Temperatura, viento, racha, precipitación, presión, humedad; observación puntual | Estaciones 1800 m y 1850 m; no por pista | Publicación nominal horaria; transmisión puede retrasarse. STALE si observación supera 2 h | Nota legal AEMET permite reutilización comercial de documentos sujetos a ella; verificar condiciones específicas del producto y conservar metadatos | «Fuente: AEMET» o texto de atribución de su nota legal; fecha de actualización si está disponible | Última observación válida de la misma estación marcada STALE; si no existe, no disponible | **OK_COMERCIAL** |
| AEMET predicción de montaña Pirineo Aragonés | Predicción narrativa diaria: cielo, precipitación, cota de nieve, temperatura y viento | Región Pirineo Aragonés; no pronóstico por estación/pista | Por boletín publicado; almacenar issued/valid/fetched; no asumir horario | Nota legal AEMET permite reutilización comercial de documentos sujetos a ella; revisar condiciones específicas del producto | «Fuente: AEMET» y conservar fecha/metadatos; no sugerir respaldo | Último boletín AEMET con etiqueta STALE; en su ausencia, no disponible | **OK_COMERCIAL** |
| Copernicus CLMS High Resolution Snow & Ice products (HR-WSI) | Cobertura fraccional de nieve y nieve húmeda/seca, según producto | Raster europeo; resolución/área según producto y versión; no espesor ni apertura de pista | Según ciclo de publicación del producto; no tiempo real | FAQ oficial CLMS autoriza todos los usos, incluido comercial; comprobar ficha, versión, términos y calidad del producto concreto | Atribución CLMS/Copernicus y referencia al producto/versionado; conservar metadatos | Último raster válido con fecha/QA; si no existe, no disponible | **OK_COMERCIAL** |
| Copernicus ERA5-Land | Reanálisis histórico meteorológico horario: variables atmosféricas/superficie | Grid de aproximadamente 9 km; no microclima de pista | Histórico con retraso de producción; no tiempo real | Productos CDS bajo licencia CC BY 4.0 desde 02-07-2025; uso comercial permitido | Atribución Copernicus Climate Change Service, cita del catálogo CDS y dataset exacto; disclaimer requerido por licencia | CERRA si variable/periodo/soporte son equivalentes y se registra como fuente distinta; si no, no disponible | **OK_COMERCIAL** |
| Copernicus CERRA / CERRA-Land | Reanálisis regional europeo, variables atmosféricas/superficie | Europa; CERRA 5,5 km nominal, CERRA-Land según producto | Histórico; el periodo disponible depende del producto; no tiempo real | Productos CDS bajo CC BY 4.0; uso comercial permitido | Atribución Copernicus Climate Change Service y cita del catálogo/dataset exacto | ERA5-Land solo con variable y soporte compatibles; si no, no disponible | **OK_COMERCIAL** |
| MITECO ERHIN — campañas de campo | Espesor y densidad medidos en pértigas/campañas; telenivómetros | Red pirenaica y subcuencas; estación concreta debe comprobarse frente a Formigal/Panticosa | Campañas estacionales; telenivómetros según sensor/feed | La cartografía de localización publicada por MITECO es libre con atribución. No se ha verificado una licencia comercial explícita aplicable a cada serie bruta de campaña/telemetría | Para cartografía: «© Ministerio para la Transición Ecológica y el Reto Demográfico». Para series, atribución según ficha/entrega | AEMET para meteorología, nunca como sustituto de espesor; si no hay serie autorizada, no disponible | **CONDICIONAL** |
| CHE-SAIH Ebro | Datos hidrometeorológicos y telenivómetros donde existan | Red de cuenca Ebro; estaciones y variables concretas por verificar | La web describe adquisición en intervalos de 15 min para algunas variables; no se presupone que aplique a nieve ni a todas las estaciones | No se ha localizado licencia de reutilización comercial/redistribución aplicable al dataset específico. Acceso web no basta | Según términos que acompañen a cada dataset/exportación; pendiente de confirmación | AEMET para meteorología de estación; no sustituye nieve/espesor | **CONDICIONAL** |
| Aramón parte/pistas/remontes/webcams/mapa | Estado operativo, espesores/parte, imágenes y geometrías | Formigal y Panticosa; granularidad según operador | Según operador; frecuencia no medida | No hay autorización comercial escrita ni licencia de reutilización acreditada. No scraping, copia, almacenamiento ni redistribución | Si se obtiene permiso: texto contractual y atribución exigida por Aramón | Enlace a página oficial; estado en NIEVE «no disponible / no autorizado» | **NO_COMERCIAL** |
| Open-Meteo Free API | Forecast meteorológico | Coordenadas de consulta | Según proveedor/modelo | Términos de la API Free limitan uso no comercial; excluida del producto comercial y de su ciclo de ingesta | No aplica: no usar en build comercial | AEMET diario y reanálisis Copernicus histórico; no sustituyen forecast horario | **NO_COMERCIAL** |
| Open-Meteo Customer API | Forecast meteorológico | Coordenadas de consulta | Según plan contratado | Servicio comercial de pago; excluido por presupuesto 0,00 € y no configurado | Según contrato comercial, si se contratase | AEMET y Copernicus, con limitaciones de frecuencia/latencia declaradas | **CONDICIONAL** |

## Reglas de activación

1. Un estado OK_COMERCIAL no significa conector live. Cada adaptador debe superar pruebas de descarga, parsing, procedencia, cobertura y frescura.
2. CLMS/ERA5-Land/CERRA son productos históricos o de baja latencia. No describirlos como tiempo real.
3. ERHIN: la licencia abierta de la capa cartográfica de localización no se extiende automáticamente a los datos brutos de campañas ni a telemetría.
4. CHE-SAIH: solicitar o revisar condiciones del producto concreto antes de ingerir o redistribuir.
5. Aramón: enlace externo únicamente hasta autorización escrita.
6. No convertir ausencia en cero. No sustituir espesor por cobertura satelital ni predicción regional por dato de pista.

## Referencias oficiales de licencia y producto

- AEMET, nota legal y reutilización comercial: https://www.aemet.es/es/nota_legal
- AEMET, portal de datos abiertos: https://www.aemet.es/es/datos_abiertos
- CLMS, uso comercial permitido: https://land.copernicus.eu/en/faq/data-use-terms-and-conditions/can-i-use-clms-data-for-commercial-purpose
- CLMS, productos de nieve: https://land.copernicus.eu/en/products/snow
- Copernicus CDS, licencia CC BY y condiciones de uso: https://forum.ecmwf.int/t/cc-by-licence-to-replace-Licence-to-use-Copernicus-Products-on-02-July-2025/13464
- ERA5-Land, cita y atribución: https://confluence.ecmwf.int/pages/viewpage.action?pageId=414581981
- CERRA, descripción y disponibilidad: https://climate.copernicus.eu/copernicus-regional-reanalysis-europe-cerra
- MITECO ERHIN, programa y productos: https://www.miteco.gob.es/es/agua/temas/evaluacion-de-los-recursos-hidricos/erhin/info-programa-erhin.html
- MITECO ERHIN, condiciones de cartografía: https://www.miteco.gob.es/es/cartografia-y-sig/ide/descargas/agua/programa-erhin.html
- CHE-SAIH Ebro, portal de datos: https://saihebro.es/datos/
- Open-Meteo, términos Free: https://open-meteo.com/en/terms
- Aramón, transparencia/compliance: https://www.aramon.com/transparencia-compliance.html

No se ha incorporado ningún contenido de Aramón. La licencia de un dataset o portal no acredita automáticamente la licencia de un producto derivado, un servicio API ni los datos de terceros que pueda contener.
