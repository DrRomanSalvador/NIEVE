# Criterios de aceptación — RC1 / MVP comercial en modo sombra

Este documento define T1–T12 para la entrega actual. No atribuye significado retroactivo a un número sin definición ni convierte una autorización del propietario en evidencia técnica o jurídica.

## Puerta de merge B2

Una PR solo puede fusionarse si, sobre su HEAD exacto:

1. Se revisó el diff completo, incluidos ficheros generados, workflows, dependencias y documentación.
2. No introduce inicialización no protegida ni nuevas rutas DDL/DML fuera de los caminos aprobados.
3. Todos los jobs obligatorios de CI del evento pull_request terminaron con conclusión SUCCESS sobre el HEAD exacto.
4. No modifica ficheros científicos protegidos, umbrales ni el SHA-256 canónico, salvo que el cambio esté explícitamente autorizado y validado.
5. GitHub informa que la PR es mergeable.

Registrar PR, HEAD, diff, análisis de inicialización, ficheros protegidos y run/job exactos.

## T1–T12 — aceptación del MVP de evaluación

| ID | Criterio | Evidencia mínima | Estado de referencia |
|---|---|---|---|
| T1 | Alcance comercial definido | Oferta de piloto técnico en modo sombra, exclusiones y entregables | PASS — docs/COMMERCIAL_MVP_0.6.1.md |
| T2 | Funciones de producto descritas sin sobrepromesa | API, visor, cinco horizontes, procedencia y herramientas geoespaciales | PASS — README.md y FAQ |
| T3 | Demo y CI reproducibles | Demo limpia, pytest, PostgreSQL/PostGIS, Playwright, paquete comercial y governance | PASS — CI #1088 global success; anomalía de estado en commercial-package documentada |
| T4 | Despliegue de referencia | Deployment SUCCESS y estado de servicios Railway | PASS CONDICIONAL — deployment 51bf1b55; servicios ONLINE; GET post-deploy no verificado |
| T5 | Persistencia y readiness | Default fail-closed, readiness de solo lectura, runtime variable y backup identificados | PARTIAL — default de código false; runtime no verificado; sin backup manual |
| T6 | Licencia meteorológica comercial | Plan comercial o feed del cliente con derechos suficientes | PENDING DATA/PROVIDER — Open-Meteo Free es no comercial; no consta plan comercial |
| T7 | Geoespacial y cartografía | Licencias, atribución, procedencia, límites de geometrías y datos reales | PARTIAL — OSM ODbL y Sentinel open; geometrías OSM candidatas; datos de campo no verificados |
| T8 | Claims y seguridad de uso | Aviso funcional, separación FIXTURE/MODELADO/OBSERVADO y exclusiones operativas | PASS DOCUMENTAL — no equivale a revisión jurídica |
| T9 | Seguridad de infraestructura | No exponer Postgres, secretos fuera del repo, estado de backup y cambios Railway revisados | PARTIAL — patch público TCP 5432 no aplicado; no hay backup manual |
| T10 | Paquete comercial | Deck de ocho diapositivas, one-pager, FAQ, demo y manifest de build | PASS DOCUMENTAL — validar artefactos del run exacto de PR |
| T11 | Contratación y precio | Presupuesto con alcance, coste de proveedores, acuerdo cumplimentado y revisión jurídica | PENDING CLIENT/LEGAL — no hay tarifa ni acuerdo aprobado |
| T12 | Aceptación y validación | Datos independientes, protocolo previo, métricas comparables e informe | PENDING CLIENT DATA — sin datos independientes no se evalúa desempeño científico |

## Clasificación de release

- OFFERABLE_SHADOW_PILOT: se puede presentar una oferta de evaluación técnica, con presupuesto individual, datos licenciados y modo sombra. No equivale a contrato listo para firma.
- SELLABLE_TODAY: exige T1–T12 PASS para el alcance contratado, fuente comercial habilitada, condiciones jurídicas revisadas y precio aprobado.
- OPERATIONAL_PRODUCT: fuera del alcance RC1; exige validación científica y de campo independiente, aprobación operativa y controles adicionales. No se declara.

## Reglas de datos y producción

- La API gratuita de Open-Meteo solo admite uso no comercial. Para un piloto remunerado se necesita su plan comercial o una fuente alternativa licenciada.
- OpenStreetMap: ODbL y atribución; revisar obligaciones sobre bases derivadas y separar los tiles.
- Copernicus Sentinel: datos Sentinel abiertos según su aviso legal; no extrapolar la licencia a todos los contenidos del portal.
- No convertir GPS, geometría OSM, píxeles Sentinel ni DEM sin calibración en espesor, densidad, estado de pista, apertura o seguridad.
- No usar datos sintéticos como observaciones reales.
- No llamar a endpoints de predicción/alertas en producción como prueba: generan persistencia.
- No exponer Postgres mediante proxy TCP público como requisito del MVP.
- No revelar secretos, tokens ni URLs de conexión.

## Etiquetas de evidencia

- VERIFICADO: confirmado directamente con SHA, CI/job, respuesta, salida de herramienta o archivo.
- MODELADO: cálculo, simulación, regla o salida no calibrada.
- AUSENTE / NO VERIFICADO: no disponible, no ejecutado o no comprobado.

Un handoff histórico no equivale a verificación actual.
