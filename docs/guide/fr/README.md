# Guide NIEVE — français

**État éditorial :** brouillon traduit automatiquement ; aucune révision humaine enregistrée.

## 1. Premiers pas
Abrir el visor, seleccionar Formigal o Panticosa y revisar conexión, persistencia y aviso experimental. Seleccionar fuente y horizonte antes de interpretar una salida. El modo demostración debe mostrar EJEMPLO – NO REAL.

## 2. Lire le visualiseur et la carte
El catálogo enumera pistas del dominio del modelo. El mapa solo dibuja geometrías con procedencia y estado publicable. La API actual devuelve FeatureCollection vacía con meta.status=no_geometry mientras no exista un conjunto geométrico aceptado. No completar el mapa con líneas sintéticas.

## 3. Niveaux de criblage et ce qu'ils NE signifient PAS
Son categorías internas para ordenar la revisión de señales. No equivalen a condiciones de pista, decisiones operativas, observaciones oficiales ni instrucciones. No inferir el estado de una pista a partir de un color o una probabilidad.

## 4. Données et limites
Clases admitidas: MODELADO, SATELITE, MEDIDA_ESTACION_PUBLICA, MEDIDA_ESTACION_CLIENTE, OSM y FIXTURE. Mantenerlas separadas. Una previsión meteorológica no es una medición de estación. Una observación sectorial no es una medición individual de pista. GPS describe un recorrido; no mide espesor o densidad. DEM describe elevación del terreno; no la superficie de nieve. Sentinel-1/2 no entrega por sí solo espesor calibrado.

Cada geometría publicable debe llevar provenance, license, fetched_at, sha256, geometry_status y positional_accuracy_m. Publicar precisión posicional solo si una fuente trazable la cuantifica; en otro caso, marcarla ausente/no verificada.

## 5. Messages d'état
- cargando: consulta en curso.
- no_geometry: no hay geometría aceptada.
- no_data: no hay serie temporal de sectores publicada.
- error: consulta fallida.
- demostración: contenido sintético con marca EJEMPLO – NO REAL.
- sin_conexión: sin red; mostrar la edad del snapshot almacenado.
- /ready informa de preparación de persistencia, no de disponibilidad operativa de la estación.

## 6. Exporter
GeoJSON y PNG deben conservar atribución, licencia, fecha, hash y disclaimer. No exportar imágenes sin metadatos de procedencia. Una colección vacía debe seguir vacía; no añadir geometría de relleno.

## 7. Protocole pilote pour le personnel de station
1. Definir sectores, responsables y periodo por escrito.
2. Acordar mediciones independientes, unidades, instrumento, hora UTC y localización.
3. Registrar origen e incertidumbre de cada medición.
4. Mantener el sistema en modo sombra; no cambiar procedimientos operativos.
5. Comparar salidas con observaciones independientes y registrar discrepancias.
6. Marcar como ausente cualquier fuente sin trazabilidad suficiente.
7. Cerrar el periodo con informe de cobertura, límites y datos faltantes.

## 8. Guide opérateur
Demo local de un comando: scripts/demo.sh. El modo sintético se selecciona con DATA_MODE=demo y no representa observaciones reales. Comprobar GET /health y GET /ready. El segundo endpoint informa solo de la preparación de persistencia. Los cambios de esquema se ejecutan mediante el flujo de migración, no mediante peticiones de usuario. No hacer pruebas de escritura en producción.

## 9. FAQ acheteur technique
1. ¿Qué cubre el producto? Un visor experimental y contratos API para capas de evidencia y salidas de cribado; no es un sistema oficial de operación.
2. ¿Qué estaciones están en alcance? Formigal y Panticosa son dominios separados.
3. ¿Hay geometrías disponibles? La API devuelve colección vacía hasta existir un conjunto aprobado y trazable.
4. ¿De dónde procede la geometría? La procedencia se declara por feature; OSM requiere atribución y cumplimiento ODbL.
5. ¿OSM equivale a cartografía oficial? No; es cartografía comunitaria y debe identificarse así.
6. ¿Qué significa positional_accuracy_m? Incertidumbre posicional documentada; no se infiere de la resolución del mapa.
7. ¿Las imágenes satelitales miden espesor? No sin calibración independiente y método documentado.
8. ¿Un track GPS demuestra condiciones de pista? No; describe movimiento y localización.
9. ¿Una medida sectorial representa cada pista? No; debe conservarse su ámbito espacial.
10. ¿Qué significa 24h o 7d? Una ventana temporal del contrato; no implica una serie horaria completa.
11. ¿Los colores son instrucciones? No; representan categorías o salidas modeladas.
12. ¿Qué indica /ready? Si la persistencia está preparada para operaciones que la requieren.
13. ¿Qué significa HTTP 503? La operación no puede continuar en el estado actual; consultar el detalle técnico sin suponer la causa.
14. ¿Funciona sin conexión? La PWA puede conservar shell y respuestas API almacenadas; debe mostrar la edad. Los tiles requieren un PMTiles local.
15. ¿Cómo se comprueban los datos? Con procedencia, licencia, fecha, hash, controles de calidad y contraste independiente documentado.

## 10. Glossaire
- MODELADO: salida calculada por reglas o modelo.
- SATELITE: producto orbital con producto, fecha, bandas y máscaras identificados.
- MEDIDA_ESTACION_PUBLICA: dato publicado por operador o fuente pública identificada.
- MEDIDA_ESTACION_CLIENTE: dato aportado por estación cliente con protocolo y responsable.
- OSM: dato comunitario OpenStreetMap sujeto a ODbL.
- FIXTURE: dato sintético de prueba, no real.
- Modo sombra: ejecución paralela sin intervenir en operaciones.
- Snapshot: captura inmutable de entradas y procedencia.

## 11. API et OpenAPI
OpenAPI se genera desde FastAPI en CI. Endpoints:
- GET /api/v1/map/config
- GET /api/v1/map/pistes?resort=formigal|panticosa
- GET /api/v1/map/sectors?horizon=24h|48h|72h|7d|14d

Las respuestas de geometría y sectores usan GeoJSON FeatureCollection. Consultar /openapi.json para el esquema de la versión desplegada.
