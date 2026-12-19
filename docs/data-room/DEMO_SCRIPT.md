# Guion de demostración NIEVE — 10 minutos

**Objetivo:** mostrar el producto sin confundir datos reales, modelos, reanálisis y fixtures.  
**Precondición:** ejecutar el entorno demo separado de producción. La demo local descrita por `scripts/demo.sh` utiliza datos meteorológicos sintéticos y PostGIS local; no representa observaciones reales.

## 0:00–1:00 — Identidad y alcance

- Abrir NIEVE y explicar que el piloto cubre dos referencias: Formigal-Sarrios y Panticosa-Petrosos.
- Mostrar la fecha/hora UTC y el modo activo: DEMO o LIVE.
- Declarar que los fixtures sintéticos son exclusivamente demostrativos.

## 1:00–3:00 — Observación local

- Seleccionar Formigal 9445L y Panticosa 9451F.
- Mostrar fuente, hora de observación, hora de descarga, unidad y estado de frescura.
- Si no existe captura actual, mostrar UNAVAILABLE/STALE y el motivo. No sustituir por forecast.
- Mostrar SAIH N014 solo si el feed real y sus derechos están verificados.

## 3:00–5:00 — Forecast e incertidumbre

- Mostrar cada modelo por separado: proveedor, ciclo, lead, paso, variable y unidad.
- Presentar AIFS determinista y ENS únicamente cuando estén ingeridos y persistidos.
- Mostrar AEMET 48 h como contraste si está disponible.
- Si falta un modelo, indicar que no está disponible. No rellenar huecos ni fusionar fuentes sin calibración.

## 5:00–7:00 — Nieve satelital

- Mostrar producto, sensor, fecha de adquisición, resolución, CRS y QA.
- Distinguir cobertura/fracción de nieve, nieve húmeda y SWE derivado.
- No convertir una clasificación satelital en espesor de nieve local.

## 7:00–8:30 — Riesgo y límites

- Mostrar BPA con fecha de emisión y ámbito.
- Aclarar que el boletín no es una predicción de seguridad por pista ni sustituye protocolos profesionales.
- Mostrar fuentes stale, no disponibles y datos ausentes.

## 8:30–10:00 — Exportación y trazabilidad

- Exportar CSV/PDF y abrir el manifiesto de procedencia.
- Explicar el estado del backtest: métricas solo si existen observaciones independientes emparejadas y un split temporal.
- Cerrar mostrando el data room, exclusiones y criterios de aceptación.

## Checklist antes de una demo externa

- [ ] Confirmar que no se muestra DEMO como LIVE.
- [ ] Verificar hora UTC y frescura de cada fuente.
- [ ] Ocultar o etiquetar fixtures y datos sintéticos.
- [ ] Verificar que no se atribuyen datos públicos a Aramón.
- [ ] Verificar licencias y atribución de cada capa.
- [ ] No presentar MAE/RMSE/CRPS/Brier/F1 sin dataset y evaluación reproducibles.
- [ ] No presentar “tiempo real”, “siempre activo”, “todas las pistas” ni SLA.
- [ ] No presentar estados operativos de pistas sin autorización.

**La demo solo se considera demostración de datos reales si cada fuente visible tiene un registro de adquisición y validación verificable.**
