# ADR-S9B-001 — mapa sin dependencias cartográficas en tiempo de ejecución

- Estado: ACCEPTED_FOR_IMPLEMENTATION / IMPLEMENTATION_BLOCKED
- Fecha: 2026-12-14
- Alcance: S9b, D1
- Archivos protegidos: ninguno modificado

## Contexto verificado en main

1. `frontend/index.html` carga Leaflet CSS 1.9.4 desde jsDelivr.
2. `frontend/app.js` intenta cargar Leaflet JS desde jsDelivr y, como fallback, UNPKG.
3. `frontend/app.js` consulta `/api/geospatial/pistes` al cargar o cambiar estación.
4. El backend `backend/app/geospatial_pipeline.py` descubre geometrías mediante Overpass. No existe aún un conjunto estático completo `data/geometry/*.geojson` con licencia, atribución, fuente y fecha por geometría.
5. La capa base actual usa IGN PNOA WMS. No se observa una capa de teselas públicas OSM en la configuración del mapa.
6. La vista esquemática se agrupa por sector y no representa posiciones reales; debe seguir rotulada como esquema.

## Decisión

- El estado objetivo es servir una librería cartográfica versionada desde `/static/vendor/`, nunca desde CDN.
- El navegador y las peticiones de usuario no consultarán Overpass. Las geometrías solo se publicarán como GeoJSON estático generado en CI, después de validar ODbL, atribución, fuente, fecha y correspondencia con el catálogo.
- Si no existe geometría estática válida, la UI debe explicar su ausencia; no se generará geometría sintética.
- No se habilitarán teselas públicas OSM. IGN/PNOA solo podrá seguir como fuente remota tras comprobar términos aplicables a WMS, redistribución, almacenamiento y caché PWA. Alternativamente, PMTiles propios requerirán acreditar el derecho de descarga, adaptación y redistribución del producto concreto.
- La vista esquemática se rotulará literalmente «Esquema, no posiciones reales».

## Evidencia jurídica consultada (2026-12-14)

- El catálogo de PNOA en datos.gob.es enlaza las condiciones de uso del IGN para WMS/WMTS y señala CC BY 4.0 en la ficha de reutilización. Esto acredita reutilización con atribución a nivel de catálogo, pero no sustituye la revisión de las condiciones del servicio concreto para cachear o redistribuir teselas.
- El CNIG indica que los productos y servicios se rigen por condiciones compatibles con CC BY 4.0 y requieren reconocimiento de origen y propiedad.
- No se ha obtenido ni revisado todavía el texto íntegro del PDF de condiciones IGN en esta misión. Por tanto, almacenamiento persistente, precache PWA y redistribución de tiles quedan BLOCKED_OWNER.

Fuentes:
- https://datos.gob.es/en/catalogo/e00125901-spaignpnoama
- https://centrodedescargas.cnig.es/CentroDescargas/catalogo.do?Serie=PNOAP
- https://www.ign.es/resources/licencia/Condiciones_licenciaUso_IGN.pdf

## Bloqueos de implementación

- Leaflet no está empaquetado localmente; el repositorio aún apunta a CDN. No se ha podido incorporar el artefacto binario/versionado desde el checkout disponible en esta ejecución.
- No existe cobertura GeoJSON estática verificada para Formigal y Panticosa. El endpoint actual no puede sustituirse por datos inventados.
- No se ha comprobado el derecho de cachear/redistribuir PNOA tiles ni se han generado PMTiles.
- No se ha implementado caché de teselas PWA ni se han ejecutado pruebas de red bloqueada, Overpass caído o librería offline.

## Criterios de cierre D1

- [ ] Leaflet/MapLibre versionado en el repositorio, sin peticiones CDN.
- [ ] `data/geometry/*.geojson` generados por CI con geometry_source, geometry_status, licencia, atribución ODbL y fecha.
- [ ] Cero consultas Overpass desde navegador o peticiones de usuario.
- [ ] Fuente base con derechos de producción y caché acreditados; sin tiles públicos OSM.
- [ ] Estados cargando, sin geometría, error de capa y sin conexión.
- [ ] Pruebas automáticas de offline, caída Overpass y caché.
- [ ] Esquema rotulado «Esquema, no posiciones reales».
