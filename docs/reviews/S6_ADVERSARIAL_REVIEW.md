# S6 — revisión adversarial

**Estado:** pruebas automatizadas añadidas; resultado final pendiente del CI del SHA que incorpore este documento.

## Comprador técnico escéptico
- ¿Qué geometría se publica hoy? Ninguna: la API declara colección vacía mientras no exista un conjunto aprobado y trazable.
- ¿Qué mide cada clase? La clase de evidencia y sus metadatos deben acompañar cada capa; una salida MODELADO no se presenta como MEDIDA_ESTACION.
- ¿Puede el sistema declarar una pista abierta o cerrada? No. El lenguaje de interfaz se limita a sectores que podrían requerir revisión.
- ¿Qué ocurre si falta una fuente? La API declara no_geometry/no_data/error; no genera geometría de relleno.
- ¿Qué queda fuera? No existe aún PMTiles base ni series de sectores aceptadas; los idiomas inglés y francés están marcados como borradores.

## Intentos de romper el mapa
1. Respuesta GeoJSON vacía: el mapa debe mostrar SIN GEOMETRÍA, sin líneas sintéticas.
2. Propiedad HTML maliciosa en un feature: el popup debe escapar el texto y no crear elementos ejecutables.
3. API cartográfica fallida: el visor debe mostrar ERROR y no conservar una geometría anterior como si fuera actual.
4. Red desconectada: el shell y el último snapshot deben mostrar el estado offline y la edad del snapshot; un tile solo se obtiene desde un archivo local PMTiles.
5. Procedencia incompleta: la interfaz debe conservar la etiqueta AUSENTE / NO VERIFICADO y no atribuir precisión posicional.

## Intentos de encontrar afirmaciones sin respaldo
- Claim lint prohíbe expresiones comerciales o de certeza definidas en la misión.
- Provenance lint exige atribución ODbL, procedencia de exportación y bibliotecas locales.
- No se declaran clientes, precios, testimonios ni logotipos.
- La falta de datos de estación y geometría se declara en API y sitio.

## Límites residuales
- El PMTiles base y las geometrías de Formigal/Panticosa dependen de datos OSM aceptados, bbox verificado y archivo con hash.
- No hay evidencia de calibración de campo para espesor, densidad, porosidad o estado de pista.
- Esta revisión automatizada no sustituye una revisión jurídica ni una aceptación de la estación piloto.
