# Expediente de valoración técnica y comercial — NIEVE

**Fecha de corte:** 19-12-2026  
**Activo examinado:** repositorio aramonnieve/NIEVE, rama valuation-up-20261219  
**Propósito:** establecer qué evidencia permitiría sostener un valor superior a 12.500 €.  
**Naturaleza:** marco de valoración interna; no es tasación independiente, oferta de compra ni valoración financiera.

## 1. Conclusión a la fecha de corte

Con la evidencia disponible no es defendible afirmar que el activo terminado valga más de 12.500 €. Existe una base de software y documentación técnica, pero el predictor no está validado de forma independiente, los flujos críticos no están acreditados como operativos y el paquete comercial no está construido ni verificado.

La propuesta de piloto de 12.500 € + IVA es un precio solicitado por un servicio futuro condicionado. No es evidencia de valor de mercado, ingreso contratado, ARR, propiedad intelectual libre de cargas ni disposición a pagar.

## 2. Qué se está valorando

Separar expresamente:
- **Código y propiedad intelectual:** autoría, titularidad, licencias de dependencias, derechos de terceros y posibilidad de transferencia.
- **Producto ejecutable:** instalación limpia, configuración, migraciones, operación, monitorización y recuperación.
- **Datos y derechos:** acceso, persistencia, términos de uso, atribución y redistribución.
- **Evidencia científica:** dataset independiente, diseño temporal/espacial, baselines, resultados fuera de muestra y reproducibilidad.
- **Tracción comercial:** pilotos firmados, pagos, renovaciones, cartas de intención verificables y referencias autorizadas.
- **Coste y riesgo de sustitución:** tiempo/coste necesario para que un tercero reproduzca el activo, menos deuda técnica, dependencias y trabajo pendiente.

No sumar dos veces el mismo valor: el coste histórico de desarrollo no se suma automáticamente al valor de reposición del código.

## 3. Métodos admisibles

### A. Coste de reposición ajustado
Calcular horas demostrables por perfil × tarifa de mercado contrastada, descontando código no ejecutable, duplicado, generado sin revisión, no transferible o no probado. Añadir costes verificables de infraestructura y adquisición de datos. El resultado estima coste de reconstrucción, no precio de venta.

### B. Comparables de mercado
Usar transacciones comparables recientes de software B2B/vertical SaaS con tamaño, madurez, ingresos, retención, derechos y riesgo semejantes. Sin comparables verificables, no asignar múltiplos arbitrarios.

### C. Ingresos
Solo cuando existan contratos o ingresos recurrentes demostrables. Para proyecciones, declarar supuestos y escenarios; no capitalizar la propuesta comercial como si fuera ingreso.

### D. Valor estratégico para un comprador
Puede existir valor específico para un operador que aporte datos, distribución o integración. No cuantificarlo sin identificar comprador, ahorro/beneficio incremental medible y evidencia de disposición a pagar.

## 4. Evidencia que debe incorporarse al expediente

| Gate | Evidencia aceptable | No basta |
|---|---|---|
| Identidad y control | SHA de commit, rama, titularidad, historial y permisos | Captura de pantalla sin referencia verificable |
| Build | Instalación limpia y build reproducible en entorno documentado | README que afirme que compila |
| Tests | CI verde en HEAD exacto, logs y artefactos descargables | Badge genérico o run de otro SHA |
| Producto | Demo end-to-end con datos reales autorizados y procedencia visible | Fixtures o datos sintéticos presentados como live |
| Datos | Payloads, timestamps, QC, checksums y licencia/permiso por fuente | Catálogo de fuentes o endpoint identificado |
| Forecast | Ingesta, persistencia y consumo por el motor | Descarga GRIB aislada |
| Ciencia | Backtest temporal y espacial independiente, baselines y métricas reproducibles | Métricas sobre fixtures o reanálisis confundido con observación |
| Comercialización | SBOM, licencias, allowlist, ZIP inspeccionado y hash | Declaración de que el paquete está listo |
| Transferencia | Instalación por tercero, manual y recuperación probada | Código alojado en GitHub sin procedimiento |
| Demanda | Contrato firmado, factura/pago o LOI verificable | Precio escrito en una propuesta |

## 5. Umbral de salida para sostener >12.500 €

No declarar el umbral alcanzado hasta disponer, como mínimo, de:
1. Build reproducible y CI verde en el commit exacto entregable.
2. Demo end-to-end de Formigal y Panticosa con datos reales autorizados, estados de frescura y trazabilidad.
3. Un paquete transferible inspeccionado, con SBOM, licencias, allowlist y SHA-256.
4. Derechos claros sobre el código y permisos documentados para todos los datos incluidos.
5. Instalación limpia y aceptación por un tercero independiente.
6. Una base económica verificable: coste de reposición ajustado superior al umbral o transacción/contrato comparable que lo sostenga.

Para valorar un predictor como ventaja diferencial, además se necesita backtest independiente que demuestre rendimiento incremental frente a baselines. Sin ello, el valor se limita al software de ingestión, visualización y trazabilidad que realmente funcione.

## 6. Estado de los bloqueos observados

- El workflow .github/workflows/mvp.yml declara on: []; no se debe confundir con CI activo.
- La ruta de forecast consultada en backend/app/weather.py usa Open-Meteo público en modo public.
- El módulo backend/app/ecmwf_open_data.py indica explícitamente que las descargas no alimentan el motor de nieve.
- El checkpoint científico del 15-12-2026 clasifica el predictor como PREDICTIVE_MVP_NOT_VALIDATED.
- El expediente de build comercial declara que no hay ZIP generado, inspeccionado ni hash verificado.
- No hay evidencia en este expediente de contrato firmado, ingresos, clientes o métricas predictivas independientes.

## 7. Control de cambios

Cada nuevo gate debe registrar: fecha UTC, SHA de código, responsable, comando ejecutado, entorno, resultado, logs/artefactos, hash y limitaciones. Si no existe evidencia reproducible, el estado permanece pendiente.

**Regla de valoración:** el objetivo de superar 12.500 € orienta el trabajo, pero no altera la conclusión. El valor se eleva únicamente cuando se incorporan activos y pruebas que un comprador pueda verificar y transferir.
