# Arquitectura y estado funcional

## Arquitectura identificada en el repositorio

1. Backend Python/FastAPI y servicios de persistencia.
2. PostgreSQL/PostGIS en Railway.
3. Catálogo de fuentes en `data/SOURCES_REGISTRY.json` y YAML.
4. Ingesta meteorológica y snapshots; adaptadores para fuentes públicas.
5. Frontend con panel y selección de Formigal/Panticosa.
6. Rutas de exportación CSV/PDF descritas en el código/documentación.
7. Motor físico-estadístico experimental, no calibrado localmente.

## Estado de producción comprobado

Railway identifica servicio NIEVE live y deployment SUCCESS `d54d865f-7531-4761-8f43-7d13dbf2e50f`, asociado al SHA `280ce776...`. El servicio tiene un volumen raster de 500 MB y dominio `nieve-production.up.railway.app`. No se ha realizado en esta revisión una captura de pantalla ni una prueba funcional exhaustiva de cada endpoint.

El entorno mantiene un parche STAGED de dos cambios en Postgres y `DATABASE_PUBLIC_URL`. No se ha aplicado.

## Límites

- El estado del deployment no equivale a un conector live ni a una validación de modelo.
- El histórico de snapshots no acredita por sí solo un event store append-only completo.
- No se ha verificado email saliente ni entrega de alertas.
- No se prometen apertura oficial, seguridad, avalanchas ni condiciones de pista.
