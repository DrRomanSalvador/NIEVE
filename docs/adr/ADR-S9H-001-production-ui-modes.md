# ADR-S9H-001 — Estructura de interfaz y modo de producción

- Estado: ACCEPTED_FOR_UI; dependencias geoespaciales siguen pendientes.
- Fecha: 2026-12-14.
- Alcance: S9h / D10, D11, D13.

## Navegación y presentación
La navegación principal ofrece Hoy, Mapa, Pistas, Alertas y Datos. Hoy aparece antes de los filtros y muestra como máximo cinco eventos de 24–72 h. El catálogo utiliza renderizado por ventana (32 elementos con overscan) para no montar las 147 pistas a la vez; los sectores del esquema se presentan como acordeones. Los filtros se guardan localmente en el navegador.

## Producción, piloto y demo
La carga de ficheros Fase 5 y los procesos GNSS/DEM/Sentinel quedan ocultos por defecto. Solo se habilitan con `?mode=pilot`. Los controles FIXTURE solo aparecen con `?mode=demo`. La opción de meteorología sintética también se oculta fuera del modo demo.

## Datos y procedencia
Sentinel y DEM dejan de ocupar la vista principal del mapa. Su estado, fuentes y limitaciones se explican en Datos. No se muestran botones de funciones pendientes en el modo normal.

## Diseño móvil
La barra de navegación es sticky, los objetivos táctiles principales tienen al menos 44 px y el layout evita anchura horizontal adicional. La lista se renderiza por ventanas de 32 pistas; la estimación de altura de fila es 58 px y se debe revisar visualmente en navegadores objetivo.

## Límites
La librería Leaflet sigue cargándose desde CDN y Overpass sigue siendo una dependencia runtime en la rama base. Este ADR no declara resuelta la independencia offline del mapa de S9b. La geometría estática licenciada, caché PWA y PMTiles siguen pendientes.
