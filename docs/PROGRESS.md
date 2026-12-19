# Registro de avances — NIEVE

Protocolo para que ningún avance se pierda cuando se agote el presupuesto de
trabajo de una sesión. Complementa `STATUS.md` (alcance declarado) y
`CHANGELOG.md` (histórico de cambios); no los sustituye.

## Reglas de la sesión

1. Un avance = un commit pequeño, reversible y con mensaje de una línea.
2. Antes de cerrar una sesión, anexar una entrada a `progress/ledger.jsonl` con
   `python scripts/progress_ledger.py --expected-sha <sha_main>`.
3. Un avance sin evidencia ejecutada se registra como NO VALIDADO, no como hecho.
4. No se anexan valores inventados: si una fuente o campo falta, se registra
   AUSENTE y el script devuelve código de salida distinto de cero.
5. El ledger no contiene credenciales, claves ni datos personales; solo estado de
   despliegue y hashes de respuesta.

## Formato

Una línea JSON por comprobación, esquema `nieve.progress/1`:

- `captured_at`: instante UTC de la captura.
- `probe_url`, `http_status`, `body_sha256`: evidencia de la respuesta real.
- `observed`: campos de `/api/health` (`build_sha`, `model_version`, `mode`,
  `forecast_mode`, `pistes_seeded`, `persistence.state`, `persistence.schema_ready`, ...).
  Un campo no devuelto por el servicio se anota como `AUSENTE`, nunca como cero.
- `deploy_sync`: `SINCRONIZADO` o `DESFASE` frente a `--expected-sha`.
- `label`: `VERIFICADO`, `NO VALIDADO` o `AUSENTE`.

## Uso

```bash
python scripts/progress_ledger.py --dry-run            # no escribe, imprime la entrada
python scripts/progress_ledger.py --expected-sha <sha> # anexa a progress/ledger.jsonl
```

El script solo usa la biblioteca estándar y únicamente realiza peticiones GET.

## Estado observado (2026-12-19)

- `/api/health` de `https://nieve-production.up.railway.app` respondió 200
  [VERIFICADO].
- `build_sha` servido: `ff2ed049a2e500af4849e4f920a3d8378643c001`, idéntico al
  último commit de `main` en el momento de la comprobación [VERIFICADO].
- `model_version` 0.6.1, `mode` public, `pistes_seeded` 101,
  `persistence.state` ready [VERIFICADO].
- `commercial_forecast_configured` false: la previsión comercial no está
  configurada en el servicio [VERIFICADO]; su efecto sobre la salida no se ha
  evaluado en esta comprobación [NO VALIDADO].
- Panticosa, geometría por pista, estado de apertura y validación científica
  independiente siguen fuera de alcance según `STATUS.md` [AUSENTE].

## Siguiente avance propuesto

Ampliar el ledger a `/ready` y a la identidad de snapshot, de modo que cada
sesión deje evidencia de la puerta de release además del estado de salud. Sin
cambios en el runtime ni en la base de datos.
