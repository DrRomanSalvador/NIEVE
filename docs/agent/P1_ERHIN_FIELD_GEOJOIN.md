# P1 L1 — georreferenciación de mediciones de campo ERHIN 2013/14

## Fuentes

- Informe de mediciones de campo ERHIN 2013/14: profundidades y densidades por estación, con códigos de estación, cota y fecha.
- Inventario geográfico oficial de pértigas y telenivómetros ERHIN en GML INSPIRE, descargado solo tras verificar robots.txt.
- Las mediciones y el inventario GIS son fuentes distintas; el enlace se realiza por código exacto de estación. El nombre normalizado solo se usa como fallback cuando el registro no declara conflicto de nombre y la coincidencia es única.

## Reglas del join

- Sin nearest-neighbour, fuzzy matching ni inferencia por proximidad.
- Código de estación exacto tiene prioridad.
- Nombre normalizado solo como fallback único y no conflictivo.
- Geometría debe ser Point con CRS declarado y transformable a EPSG:4326.
- Duplicados, geometrías no puntuales, CRS inválido y falta de coincidencia quedan explícitos.
- Filas UNREAD, profundidad ausente/inválida y flags de calidad no son elegibles para validación.
- Los flags de visibilidad y conflictos de nombres se conservan; no se corrigen por intuición.

## Semántica y límites

- Son mediciones puntuales de espesor de nieve de 2014, no datos de pista ni cobertura resort-wide.
- Una coincidencia GIS exacta solo convierte el registro en candidato a validación puntual independiente.
- El conjunto es una campaña histórica, no una serie temporal suficiente para calibrar el predictor operativo.
- No se puede comparar con el modelo hasta disponer de hindcast meteorológico/nivológico para fecha, cota y punto coincidentes.
- El informe original mantiene estado PROVISIONAL_SUBJECT_TO_REVIEW y el uso comercial/redistribución requiere revisión de términos.
- La fuente GIS requiere atribución MITECO; el estado de licencia de las observaciones del informe se mantiene separado.

## Activación

La fuente solo pasa a candidato de validación tras el sondeo live que confirme descarga GML, CRS, código exacto y al menos una fila medida elegible. Aun así no se marca como calibración empírica ni se conecta al motor productivo.

## Sondeo real de acceso — 15/12/2026

[VERIFICADO] CI #1577 consultó `https://gis.miteco.gob.es/robots.txt` y recibió un error de acceso; el adaptador devolvió `ROBOTS_UNVERIFIED`. No descargó ningún GML ni intentó otra ruta para eludir la política. Por tanto:
- No hay coordenadas GIS descargadas en este sondeo.
- No hay matches espaciales observados.
- No hay puntos elegibles para validación independiente.
- El join está implementado y probado con fixtures, pero su salida con datos oficiales reales permanece AUSENTE / NO VERIFICADA.
