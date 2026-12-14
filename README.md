# NivoFusion-Pyrenees (NIEVE)

**Versión de software:** 0.6.1  
**Estado comercial:** oferta de piloto técnico de evaluación en modo sombra.  
**Estado científico:** experimental; sin validación independiente para uso operativo.

NivoFusion-Pyrenees reúne previsión meteorológica, catálogo sectorial, indicadores físicos modelados, trazabilidad de capturas y un visor web. Su uso comercial admisible en esta fase es un piloto de evaluación técnica, con fuentes de datos cuyo uso comercial esté expresamente autorizado. No es un sistema de explotación de estaciones.

## Oferta disponible

El producto puede presentarse como un piloto de evaluación en modo sombra para una estación u operador. El alcance propuesto es de 4–8 semanas y se concreta con el cliente antes de empezar.

Entregables propuestos:
- inventario de datos, fuentes, licencias, unidades y cobertura;
- visor de escenarios y procedencia;
- registro de capturas meteorológicas e identificadores de contenido;
- revisión de geometrías y observaciones facilitadas o autorizadas por el cliente;
- informe de cobertura, calidad, ausencias y discrepancias;
- plan de validación posterior, si existen observaciones independientes comparables.

El precio no está fijado en el repositorio. La oferta se cotiza según estación, alcance geográfico, datos, integraciones, duración y entregables. El acuerdo de piloto y el aviso legal siguen siendo borradores sujetos a revisión jurídica.

## Capacidades implementadas

- API FastAPI para salud, readiness, catálogo, escenarios, alertas y análisis geoespacial.
- Cinco horizontes discretos: 24 h, 48 h, 72 h, 7 días y 14 días.
- Indicadores modelados de continuidad física y cribado ROS.
- Identidad SHA-256 canónica de snapshots meteorológicos y registro separado de capturas.
- Persistencia PostgreSQL/PostGIS y sonda de readiness de solo lectura.
- Visor web con procedencia y estados de datos.
- Análisis en memoria de tracks GPX, GeoJSON y CSV; DEM GeoTIFF/COG y productos Sentinel, cuando el cliente aporta ficheros y metadatos compatibles. La disponibilidad de estos formularios no acredita que existan productos reales procesados para una estación.

## Estado técnico comprobado — 14 diciembre 2026

- [VERIFICADO] main en ec1071f5f60f813cca462bff706ba688295ae0c3.
- [VERIFICADO] CI post-merge #1088, run 49301267638: conclusión global success; los siete jobs devuelven conclusión success. El API de GitHub conserva una anomalía en commercial-package (status=in_progress, conclusion=success).
- [VERIFICADO] Railway deployment 51bf1b55-7a2c-44e7-bf4d-8d398137fa0f: SUCCESS. NIEVE y Postgres aparecen ONLINE, 1/1 réplica cada uno, sin warnings, críticos ni fallos recientes.
- [AUSENTE / NO VERIFICADO] No se ha podido completar una lectura HTTP posterior al despliegue de /ready, /health o /api/health; el transporte disponible no accede al host.
- [AUSENTE / NO VERIFICADO] El valor efectivo de PERSISTENCE_AUTO_INIT en el proceso Railway no se ha leído. El valor por defecto del código es false; no demuestra el valor del runtime.
- [VERIFICADO] La base Postgres reporta tablas de catálogo, predicciones, capturas, snapshots y observaciones. Estos recuentos de filas no constituyen una auditoría de integridad científica.
- [VERIFICADO] No hay backup manual registrado. Existe un patch Railway pendiente que añadiría un proxy TCP público al puerto 5432 y DATABASE_PUBLIC_URL; no se ha aplicado y no forma parte del MVP.

Aplicación: https://nieve-production.up.railway.app/

## Licencias de datos para uso comercial

- **Open-Meteo:** su API gratuita está limitada a uso no comercial. Para un producto o piloto de pago se requiere el plan comercial de Open-Meteo o una fuente alternativa con derechos comerciales suficientes. No se debe usar el endpoint gratuito en una prestación comercial. La atribución CC BY 4.0 sigue siendo necesaria para los datos.  
  https://open-meteo.com/en/terms · https://open-meteo.com/en/pricing
- **OpenStreetMap:** datos bajo ODbL; exige atribución y puede imponer compartir bajo ODbL una base derivada. La cartografía de tiles tiene condiciones distintas.  
  https://www.openstreetmap.org/copyright
- **Copernicus Sentinel:** los datos Sentinel tienen acceso abierto, sujeto al aviso legal aplicable. El contenido del portal no tiene necesariamente la misma licencia que los datos Sentinel.  
  https://dataspace.copernicus.eu/terms-and-conditions · https://cds.climate.copernicus.eu/licences/ec-sentinel
- Las teselas IGN/PNOA, partes de nieve y cualquier otra fuente externa deben revisarse por separado antes de redistribuir o incorporarlas a un servicio de pago.

No consta una suscripción comercial de Open-Meteo ni una clave AEMET configurada en el proyecto. El piloto debe usar una fuente comercial licenciada o datos que el cliente tenga derecho a facilitar y procesar.

## Límites científicos y operativos

- No hay backtest científico externo con observaciones independientes, partición temporal y métricas acordadas.
- No hay calibración independiente por pista de espesor, densidad, continuidad o estabilidad.
- No hay cobertura GPS validada de todas las pistas ni límites oficiales de estación incorporados.
- No hay DEM ni productos Sentinel reales de Formigal/Panticosa procesados y validados en esta revisión.
- No hay feed oficial de apertura/cierre conectado.
- Los cuantiles del ensemble no son intervalos predictivos calibrados.
- Los datos sintéticos de demo no son observaciones de estación.

Las salidas no deben utilizarse para abrir, cerrar o señalizar pistas/remontes, evaluar peligro de aludes, autorizar actividades, rescate ni decisiones de seguridad u operación.

## Demo local reproducible

Requisitos: Docker Engine, Docker Compose v2 y Python 3.

~~~bash
git clone https://github.com/DrRomanSalvador/NIEVE.git
cd NIEVE
./scripts/demo.sh
~~~

La demo usa datos sintéticos y una base PostGIS local. Establece PERSISTENCE_AUTO_INIT=false; el esquema local se crea mediante el SQL de inicialización de Compose. La demo no debe describirse como una simulación basada en observaciones reales.

Para detener y eliminar el volumen local:

~~~bash
docker compose -p nieve-demo down -v
~~~

## Paquete comercial y gobernanza

CI genera un deck PPTX de ocho diapositivas y un one-pager PDF. La oferta, el alcance, el modelo de precio y los criterios de aceptación deben cerrarse por escrito para cada cliente. El acuerdo de piloto y el aviso legal requieren revisión jurídica antes de firma.

CI ejecuta pytest, integración PostgreSQL/PostGIS, Playwright, demo desde clon limpio, generación del paquete comercial, claim-lint, provenance-lint, guardia de ficheros protegidos, secret scan, pip-audit, SBOM, inventario de licencias y comprobación de enlaces.

## Documentación principal

- Oferta y alcance: docs/COMMERCIAL_MVP_0.6.1.md
- Ficha de piloto: docs/ONE_PAGER_STATION_PILOT.md
- Deck: docs/SALES_DECK_8_SLIDES.md
- FAQ: docs/TECHNICAL_BUYER_FAQ.md
- Aviso funcional: docs/LEGAL_DISCLAIMER.md
- Acuerdo de piloto (borrador): docs/PILOT_AGREEMENT_DRAFT.md
- Criterios de release: docs/agent/GATES.md
- Dossier de entrega: docs/RC1-MVP-SELLABLE-2026-12-14.md
