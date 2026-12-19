# OWNER_ACTION — PREDICTOR-REAL

Estado: BLOQUEADO. No fusionar ni desplegar.

## Única acción del propietario pendiente de credenciales
Añadir una clave gratuita y vigente de AEMET OpenData como variable `AEMET_OPEN_DATA_API_KEY` en Railway cuando se autorice una futura configuración de producción. No pegarla en el repositorio, issues, commits ni conversaciones. AEMET ha indicado que las nuevas claves tienen caducidad de tres meses; programar su renovación.

La variable no figura entre las variables del servicio Railway consultado. Sin ella, las fuentes AEMET deben permanecer `NO_DISPONIBLE`; el endpoint no debe fallar en cascada.

## Bloqueos técnicos que siguen en la rama
- El endpoint `/api/forecast?station=formigal|panticosa` ya está creado, pero aún no se ha ejecutado ni validado en runtime.
- AIFS ya tiene fetcher aislado de 15 días/60 pasos y normalizador; falta ejecutar sus tests y validar una respuesta real del proveedor.
- AEMET observaciones tienen filas etiquetadas y clasificación STALE conservadora. La predicción municipal horaria se conserva en formato nativo y aún no está normalizada a filas UTC.
- La capa CLMS no ha acreditado cobertura de píxel para ambas estaciones. ERA5-Land/CERRA no tienen adaptadores de ingestión histórica integrados.
- El endpoint meteorológico todavía no alimenta el motor físico de nieve. El motor actual espera 336 horas y AIFS entrega 60 pasos de seis horas; no se deben interpolar ni convertir a hourly.
- El build comercial todavía contiene código Open-Meteo Free en `weather.py`; la guardia por variable no demuestra exclusión física del código en el artefacto.
- Los tests nuevos y los tests de integración no se han ejecutado. CI no se ha lanzado porque no se pudo verificar la cuota gratuita disponible.
- Panel, gráficos, exportaciones CSV/PDF y capturas no se han generado.

## Estado de entrega
- Rama: `feat/multisource-free-main-20261219`
- Producción Railway permanece conectada a `main`; no se ha cambiado el autodeploy.
- Sin PR, merge, despliegue, secretos ni cambios en producción.
- Gasto: 0,00 €.
