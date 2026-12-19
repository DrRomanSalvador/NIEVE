# VALUATION BASELINE — NIEVE

**Fecha de corte:** 2026-12-19  
**Baseline solicitado:** `280ce77601d9e4aaab37ad70ed7f040da4445abc`  
**Rama de trabajo:** `valuation/valuation-up-20261219`  
**Repositorio:** `DrRomanSalvador/NIEVE` (privado)  
**Propietario GitHub:** `DrRomanSalvador`

## Identidad y congelación

Se ha creado esta rama directamente desde el commit completo indicado. No se ha modificado `main`, no se ha fusionado ninguna PR y no se ha desplegado esta rama.

El estado de Railway consultado muestra el servicio NIEVE en `SUCCESS` (deployment `d54d865f-7531-4761-8f43-7d13dbf2e50f`, 2026-12-19 16:08:13 UTC). La respuesta consultada no expone el SHA de origen del deployment. Por tanto, **no queda acreditado que el commit 280ce776 sea exactamente el commit desplegado**. La relación debe verificarse con el detalle del deployment o `/api/health`.

## Evidencia CI del commit

GitHub Actions registra para el SHA:
- `tests`: SUCCESS.
- `postgres-integration`: SUCCESS.
- `postgis-schema-integration`: SUCCESS.
- `w42-audit`: SUCCESS.
- `free-execution-policy`: SUCCESS.
- `governance`: FAILURE: el paso de clasificación de enlaces externos terminó en failure.
- `browser-e2e`: FAILURE: el paso Playwright terminó en failure; la carga de capturas/informe también falló.
- `commercial-package`, probes ECMWF y Aramón: SKIPPED.

Esto no es CI global verde. No se afirma validación científica ni de producto a partir de estos resultados.

## Producto y fuentes acreditados documentalmente

El README del baseline describe una plataforma con backend, dashboard, fuentes, exportación y persistencia; también documenta limitaciones materiales: el motor es experimental/no calibrado, no hay backtest independiente suficiente, ECMWF no está persistido correctamente en producción según el estado descrito, AEMET/SAIH no estaban configurados en la línea base anterior y Aramón no puede ingerirse sin autorización.

El README y `DATA_LICENSES.md` distinguen acceso público de derecho comercial. Open-Meteo Free está marcado como no comercial; Aramón y CHE-SAIH no tienen autorización comercial acreditada. No se atribuye a NIEVE una licencia de datos que no posee.

## Validación

La PR #190 declara que el dataset primario independiente no está adquirido: `data/raw/manifest.json` vacío y `data/normalized/observations.csv` contiene solo cabecera. Los indicadores primarios de profundidad de nieve no son calculables. La prueba auxiliar anual CERRA/ERHIN descrita en la PR no es validación del predictor NIEVE ni de un forecast diario de espesor.

**Estado: NO VALIDADO.** No se publican MAE/RMSE/bias/precision/recall del predictor sin pares independientes y backtest temporal reproducible.

## Titularidad e IP

Titular declarado por el propietario del proyecto: **Román Iglesias Salvador**, diseñador y creador de NIEVE. Este baseline no acredita por sí solo titularidad exclusiva de cada contribución histórica, ni cesiones de terceros, ni derechos sobre dependencias, datos, cartografía o contenidos externos. La revisión de autores y contratos sigue pendiente.

## Evidencia comercial

No se ha acreditado cliente, contrato, LOI, compra, despliegue pagado ni resultados económicos. El precio objetivo de 9.500–12.500 € es una hipótesis de precio para un piloto condicionado, no una tasación demostrada ni una oferta aceptada.

## Estado de valoración al corte

- Valor de reposición: **no calculado**; faltan horas verificables, tarifas comparables y coste reproducible.
- Valor de transmisión: **no acreditado**; faltan cadena de titularidad y permisos transferibles.
- Valor como piloto: **no acreditado en 8.000–12.000 €**; faltan validación, derechos y aceptación comercial.
- Referencia de trabajo anterior: 4.000–6.000 € (estimación previa, no tasación independiente).

**Conclusión:** mantener la valoración prudente en el rango previo de trabajo, sin incremento por documentación o funcionalidades no verificadas. Revisión externa necesaria para una tasación formal.
