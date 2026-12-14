# Acciones del propietario — cierre comercial

Máximo de seis acciones fuera del trabajo autónomo del repositorio:

1. **Fuente meteorológica comercial:** contratar o confirmar un plan Open-Meteo comercial y configurar `OPEN_METEO_API_KEY` y `OPEN_METEO_BASE_URL=https://customer-api.open-meteo.com/v1/forecast` en Railway → servicio NIEVE → Variables. No compartir la clave por chat. Sin esta configuración el producto permanece en modo sintético.
2. **Revisión jurídica:** revisar y aprobar `docs/LEGAL_DISCLAIMER.md` y `docs/PILOT_AGREEMENT_DRAFT.md` antes de firmar o cobrar un piloto.
3. **Datos de estación:** designar responsable y facilitar observaciones fechadas, unidades, método, ámbito sectorial, cotas y geometrías cuya cesión esté autorizada. No enviar datos personales innecesarios.
4. **Condiciones comerciales:** fijar entidad contratante, precio, impuestos, calendario, hitos y forma de pago en el acuerdo; no hay precio publicado en este release candidate.
5. **Aceptación de alcance:** confirmar por escrito que el piloto es solo Formigal y en modo sombra, sin mapa geográfico, Panticosa ni uso operativo.
6. **Control de producción:** si se decide ejecutar una migración versionada, configurar el secreto localmente y no compartirlo por chat. Comando de referencia: `gh secret set DATABASE_URL_PROD --env production < /ruta/segura/database_url.txt`. No ejecutar hasta que exista un runbook y backup aprobados.

No se necesita que el propietario comparta claves, contraseñas ni URLs de base de datos en esta conversación.
