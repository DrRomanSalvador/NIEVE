# Acciones del propietario — cierre de NIEVE

El posicionamiento admisible sigue siendo implantación y evaluación por hitos. No se ofrece un predictor de nieve validado ni decisiones automáticas de apertura, seguridad o producción de nieve.

1. **Fuentes públicas y autorizaciones:** decidir qué feeds se habilitan y aportar las autorizaciones/credenciales necesarias para AEMET, SAIH Ebro, CLMS/Copernicus y el canal GIS de ERHIN/MITECO. No enviar secretos por chat. El acceso público no acredita por sí solo derechos de reutilización comercial.
2. **Datos operativos Aramón:** facilitar, si existe autorización, geometría oficial de pistas, estaciones propias, espesor/SWE/densidad, snowmaking, pisado y etiquetas históricas de apertura/cierre, con timestamps, unidades, QC y procedencia.
3. **Seguridad de PostgreSQL:** habilitar un mecanismo de backup privado o aprobar un runner privado en la misma red Railway; realizar backup, hash y restore aislado. No aplicar `20261215_001_nwp_forecasts.sql` hasta superar esa verificación. El proxy TCP público permanece sin aplicar.
4. **Licencias meteorológicas y geoespaciales:** contratar Open-Meteo comercial y configurar su endpoint/clave si se quiere usar ese proveedor en actividad empresarial/promocional, o aprobar fuentes alternativas con derechos comerciales verificados. Revisar por separado atribución y condiciones ECMWF, Sentinel-2 y CLMS.
5. **Aceptación científica:** aprobar variables, zonas, resoluciones, horizontes, benchmarks, split temporal/espacial y métricas antes de congelar el test independiente. No se retira `UNCALIBRATED_LOCAL` hasta superar los gates.
6. **Contratación y revisión jurídica:** fijar entidad contratante, precio, impuestos, hitos, calendario, responsabilidades, SLA, soporte, propiedad intelectual, tratamiento de datos, redistribución y forma de pago.

No se necesita compartir contraseñas, claves ni URLs de bases de datos en esta conversación.
