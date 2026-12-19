# Data trust — disponibilidad y frescura de fuentes

`GET /api/ops/data-trust` responde a una sola pregunta: **¿qué fuentes están
disponibles y cuál lleva demasiado tiempo sin dato válido, según una política
declarada?**

No evalúa exactitud, condiciones de nieve, apertura, seguridad ni validez
científica. Esas exclusiones se devuelven en `limits`.

## Verdicciones

- `FRESCO`: antigüedad dentro del umbral declarado.
- `VENCIDO`: antigüedad superior al umbral.
- `SIN_DATOS`: la fuente no tiene registro de último éxito.
- `DESACTIVADO`: fuente desactivada o sin configurar.
- `SIN_POLITICA`: no hay umbral declarado para esa fuente; no se asume fresca.
- `SIN_EDAD`: la fuente no informa antigüedad; no se asume fresca.

`availability` resume el conjunto: `DISPONIBILIDAD_COMPLETA`,
`DISPONIBILIDAD_PARCIAL`, `SIN_DATOS_UTILIZABLES` o `SIN_FUENTES`.

## Política

Los umbrales de `DEFAULT_POLICY_SECONDS` son política operativa, no mediciones
ni un SLA acordado. Se pueden sobrescribir por fuente con
`TRUST_MAX_AGE_<FUENTE>_SECONDS` (p. ej. `TRUST_MAX_AGE_WEATHER_FORMIGAL_SECONDS=7200`).
Una fuente sin umbral queda en `SIN_POLITICA`, nunca como fresca implícita.

## Estado

Endpoint y evaluación unitaria [VERIFICADO] por pytest. Los umbrales por
defecto [ESTIMADA]: deben acordarse con el operador antes de presentarlos como
compromiso de servicio. Cobertura de Panticosa [AUSENTE].
