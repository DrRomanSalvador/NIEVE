# Herramientas ejecutivas P0 — guía de uso

## Alcance

La sección «P0 · Herramientas de dirección» aparece en el visor de Formigal después del resumen ejecutivo. Añade un registro local de escenarios, un libro local de decisiones y una consulta acotada de evidencia del sistema.

No sustituye una plataforma multiusuario ni una base de datos de decisiones. Los registros se guardan en el almacenamiento local del navegador y no se sincronizan con Railway ni con PostgreSQL. El usuario debe exportarlos antes de cambiar de dispositivo, borrar datos del navegador o reinstalar la aplicación.

## Escenarios

1. Introducir un nombre y las entradas hipotéticas de lluvia, cambio de temperatura, viento, coste e ingresos expuestos.
2. Guardar el escenario. Se etiqueta como `USER_INPUT_SCENARIO_NOT_OBSERVATION`.
3. La «exposición neta aritmética» resta coste introducido a ingresos expuestos introducidos. No estima pérdidas, beneficio, producción de nieve, espesor, apertura ni riesgo.
4. Los valores se muestran como hipótesis del usuario. No se conectan al motor físico ni modifican la previsión.

## Libro de decisiones

Cada registro recoge asunto, responsable escrito por el usuario, fecha de revisión, escenario opcional, alternativa/estado, evidencia, supuestos, límites y timestamp UTC. Se calcula un SHA-256 del contenido previo al campo hash cuando Web Crypto está disponible.

El hash permite detectar cambios del contenido exportado si se conserva el original, pero no es firma electrónica, sello de tiempo cualificado, almacenamiento inmutable, identidad autenticada ni cadena de custodia. El responsable es un campo de texto, no una identidad verificada. No introducir datos personales, datos sensibles o información confidencial.

## Exportación

- JSON: exporta escenarios y decisiones locales con timestamp de exportación.
- CSV: exporta el libro de decisiones para revisión tabular.
- Los ficheros deben guardarse en un repositorio controlado por el cliente con política propia de acceso, retención y backup.

## Consulta de evidencia

La consulta responde solo a categorías delimitadas:
- Readiness y persistencia: `/ready`.
- SHA de build: `/api/health`.
- Modo y configuración meteorológica: `/api/metadata`.
- Planificador y conectores: `/api/ingestion/status`.
- Número de registros de catálogo: `/api/pistes?resort=formigal`.
- Estado de mapa/geometría: limitación declarada de RC1.

Las respuestas enlazan el endpoint consultado. Si la pregunta queda fuera de estas categorías o el endpoint falla, el panel se abstiene. No es un modelo generativo, no ejecuta RAG sobre documentación privada y no emite recomendaciones.

## Datos y fuentes

Consultar [Registro P0 de fuentes](P0_SOURCE_REGISTER.md). La interfaz muestra el modo demo por defecto. El endpoint comercial Open-Meteo solo se puede activar con plan, clave y endpoint admitidos. El estado efectivo de Railway no debe suponerse a partir de los valores por defecto del repositorio.

## Limitaciones no resueltas por esta sección

- El visor incluye un mapa comunitario externo OpenSnowMap basado en OSM, centrado en Formigal y atribuido (ODbL / CC BY-SA). No es GIS oficial de Aramón, no acredita apertura y no está integrado con las alertas ni las predicciones. El esquema por sectores sigue sin representar coordenadas del catálogo NIEVE.
- No hay GIS oficial de Aramón, mediciones de campo ni datos internos de producción, agua, energía, ventas o costes.
- Los escenarios son un registro de entradas hipotéticas, no un simulador nivológico.
- El libro de decisiones es local al navegador, no multiusuario ni persistente en servidor.
- La consulta de evidencia es determinista y acotada; no es un asistente directivo RAG.
- No hay autenticación de usuarios, control de roles ni auditoría centralizada.
- Ninguna salida autoriza apertura, cierre, operación de remontes, rescate o decisiones de seguridad.


## Diccionario de KPI y vínculo de snapshot

El panel define los KPI visibles y sus límites: filas de catálogo, alertas modeladas, horizonte seleccionado, readiness y exposición neta aritmética. Las métricas de negocio/operación (ventas, margen, coste de nieve, agua, energía, aforo y rendimiento) permanecen AUSENTE / NO VERIFICADO hasta recibir datos autorizados.

El libro registra un campo «registrado por» escrito por el usuario, separado del responsable de la decisión. No es una identidad autenticada. Si el visor muestra un `snapshot_id` y un `snapshot_sha256` en los detalles técnicos, el registro copia esos valores. Si no existen, guarda `NOT_AVAILABLE` / null. El hash de la decisión se calcula sobre el contenido del registro antes de añadir el propio hash.


Referencia del cálculo psicrométrico: Stull, R. (2011), «Wet-Bulb Temperature from Relative Humidity and Air Temperature», Journal of Applied Meteorology and Climatology, DOI 10.1175/JAMC-D-11-0143.1. La publicación informa un rango de validez y errores; no valida una ventana de producción de nieve. DOI 10.1175/JAMC-D-11-0143.1; referencia y fórmula: https://www.ncl.ucar.edu/Document/Functions/Contributed/wetbulb_stull.shtml
