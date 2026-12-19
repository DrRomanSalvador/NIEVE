# ADR-S9E-001 — Diferenciación altitudinal por pista sin alterar el motor

- Estado: ACCEPTED_FOR_EXPLANATORY_ONLY; BLOCKED_OWNER para acoplamiento al motor.
- Fecha: 2026-12-14.
- Alcance: S9e / D4.

## Contexto verificado en el código

`engine.simulate` recibe una serie meteorológica horaria y una pista. El esquema meteorológico validado requiere temperatura, precipitación total, lluvia, nevada y radiación; no incorpora altura de celda meteorológica ni `freezing_level_height`. El motor contiene una corrección altitudinal interna de `0.0065 °C/m` aplicada a la altitud media de catálogo. El propio catálogo declara las cotas como proxies internos no verificados, no como altitudes topográficas medidas.

## Decisión

1. Crear `backend/app/downscale.py` aislado del motor. El gradiente de referencia por defecto es 6.5 °C/km, configurable por llamada y citado como atmósfera estándar troposférica (FAA AC 00-6B, tabla 1-2). La FAA advierte que es un promedio y que rara vez coincide exactamente con el gradiente observado; puede haber capas isotermas o inversiones. No se presenta como gradiente local observado ni calibrado.
2. La API Open-Meteo solicita `freezing_level_height` horario y conserva `elevation` de la celda meteorológica como metadatos auxiliares. Estos sidecars no se insertan en las filas horarias canónicas.
3. El cálculo de temperatura falla cerrado si la elevación de pista no tiene estado `verified`. La situación actual del catálogo devuelve `BLOCKED_UNVERIFIED_PISTE_ELEVATION`; no se producen temperaturas de pista para las cotas proxy existentes.
4. La fase se clasifica de forma independiente por comparación de altitud de pista con el nivel horario de 0 °C. Igualdad devuelve `transition`; ausencia de cualquiera de las dos cotas devuelve `unavailable`.
5. Pendiente y orientación se conservan como metadatos. No se calcula radiación topográfica.
6. Todas las salidas llevan `model_input: false`. No alimentan `engine.simulate` ni alteran probabilidades.
7. Los sidecars de nivel de congelación y elevación de celda no modifican el SHA-256 canónico: este sigue calculándose exclusivamente sobre `{"coordinates": ..., "hourly": ...}` con la serialización contractual existente.

## Bloqueo de integración con el motor

`BLOCKED_OWNER`: el motor está protegido y su interfaz actual no acepta forzamiento por pista, altura de celda ni nivel de congelación. La ampliación del contrato del motor, la sustitución de cotas proxy y la recalibración requieren decisión explícita del propietario y validación independiente.

## Pruebas requeridas

- Monotonicidad de temperatura con altitud para gradiente positivo.
- Fase favorecida a ambos lados del nivel de 0 °C y transición en igualdad.
- Valores ausentes, no finitos y rechazo de gradientes negativos; no se impone un máximo local sin evidencia.
- Pendiente/orientación sin efecto radiativo.
- Hash canónico sin mutación.

## Referencia

FAA, AC 00-6B, *Aviation Weather*, Table 1-2, lapse rate 6.5 °C/1,000 m in the troposphere:
https://www.faa.gov/documentLibrary/media/Advisory_Circular/AC_00-6B.pdf

Este valor pertenece a la atmósfera estándar. No representa una medición local de Formigal o Panticosa.
