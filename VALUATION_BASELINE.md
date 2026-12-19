# VALUATION BASELINE — NIEVE

**Fecha de corte:** 2026-12-19  
**Baseline solicitado y desplegado:** `280ce77601d9e4aaab37ad70ed7f040da4445abc`  
**Rama de trabajo:** `valuation/valuation-up-20261219`  
**Repositorio:** `DrRomanSalvador/NIEVE` (privado)  
**Titular declarado:** Román Iglesias Salvador.

## Congelación y producción

Verificación Railway por listado de deployments:
- Servicio: NIEVE.
- Deployment: `d54d865f-7531-4761-8f43-7d13dbf2e50f`.
- Estado: SUCCESS.
- Fecha: 2026-12-19 16:08:13 UTC.
- Branch: `main`.
- CommitHash: `280ce77601d9e4aaab37ad70ed7f040da4445abc`.
- Mensaje: merge PR #188.

Se creó la rama `valuation/valuation-up-20261219` directamente desde ese SHA. No se modificó `main`, no se fusionó PR #190 ni se cambió configuración o datos de Railway. Existe un patch de Railway anterior en estado STAGED (2 cambios: recurso Postgres y variable DATABASE_PUBLIC_URL); no se aplicó.

## CI observada en el SHA exacto

Workflow run: `50507888284`.

| Job | Resultado | Evidencia |
|---|---|---|
| tests | SUCCESS | pytest, SQL migrations, JS syntax y Docker config completados |
| postgres-integration | SUCCESS | integración PostgreSQL aislada |
| postgis-schema-integration | SUCCESS | pruebas de esquema, permisos y migraciones PostGIS |
| w42-audit | SUCCESS | guards de persistencia y readiness |
| free-execution-policy | SUCCESS | política de ejecución gratuita |
| governance | FAILURE | lychee: 3 enlaces marcados broken y 7 no verificados/transitorios; MITECO TLS UnknownIssuer, AEMET root 404, CNIG 502, SAIH timeout y Open-Meteo endpoints con 400/401 |
| browser-e2e | FAILURE | 116 passed, 18 failed, 46 skipped. Los 18 fallos se agrupan en dos asserts repetidos en 9 perfiles: Playwright `toBeDisabled` reporta enabled aunque el log DOM muestra el atributo `disabled` en la opción Open-Meteo. |
| artifact upload | FAILURE | GitHub informa `Artifact storage quota has been hit`; no se subió el artefacto |
| commercial-package / ECMWF probe / Aramón probe | SKIPPED | no ejecutados |

No es CI global verde. No se ha vuelto a ejecutar CI porque el almacenamiento de artefactos está agotado y el gasto debe permanecer en 0,00 €.

## Producto y fuentes

El README del baseline describe una plataforma con backend, dashboard, fuentes, exportación y persistencia. También declara que el motor es experimental/no calibrado, sin backtest independiente suficiente. El README registra un estado de persistencia ECMWF NWP incompleto (`NWP_SCHEMA_MISSING`). El estado de producción no acredita por sí mismo la ejecución de cada conector.

Open-Meteo Free está restringido a uso no comercial. Aramón no puede ingerirse ni redistribuirse sin autorización escrita. ERHIN y CHE-SAIH requieren licencia del producto exacto. AEMET y CLMS quedan sujetos a verificación por endpoint/producto y atribución.

## Validación

El README baseline indica que el predictor sigue experimental/no calibrado. La PR #190 está abierta y no fusionada al corte; su descripción declara que su rama no contiene datos primarios autorizados para el backtest (`data/raw/manifest.json` vacío y CSV normalizado solo con cabecera). No se traslada esa declaración al árbol desplegado como si ya estuviera fusionada.

**Estado: NO VALIDADO.** MAE/RMSE/bias de espesor y precision/recall ROS no son publicables sin dataset independiente, etiquetas y split temporal reproducible.

## Titularidad e IP

Titular declarado: **Román Iglesias Salvador**, diseñador y creador de NIEVE. Se añadieron en esta rama LICENSE propietaria, AUTHORS, NOTICE y COPYRIGHT.md. Son declaraciones y políticas documentales; no prueban por sí solas titularidad exclusiva de cada contribución histórica, ni cesiones, ni derechos sobre dependencias, datos, cartografía o contenidos externos. Auditoría completa de autores/contratos pendiente.

## Evidencia comercial

No se ha acreditado cliente, contrato, LOI, compra, despliegue pagado ni resultados económicos. El rango 9.500–12.500 € + IVA es un objetivo de precio condicionado para un piloto, no una tasación demostrada ni una oferta aceptada.

## Valoración al corte

- Valor de reposición: no calculado; faltan horas verificables, tarifas comparables y coste reproducible.
- Valor de transmisión: no acreditado; faltan cadena de titularidad y permisos transferibles.
- Valor como piloto: no acreditado en 8.000–12.000 €; faltan validación, derechos y aceptación comercial.
- Referencia de trabajo anterior: 4.000–6.000 € (estimación previa, no tasación independiente).

**Conclusión:** mantener el rango prudente previo de trabajo, sin incremento por documentación o funcionalidades no verificadas. Revisión externa necesaria para una tasación formal.
