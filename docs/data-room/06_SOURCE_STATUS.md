# Estado de fuentes

| Fuente | Estado comercial | Estado operativo acreditado |
|---|---|---|
| AEMET 9445L / 9451F | CONDICIONAL por endpoint/producto | Código en PR #188; CI E2E fallido; latencia live no medida |
| AEMET predicción montaña | CONDICIONAL | No se acredita ingestión live/48 h efectiva |
| ECMWF AIFS Open Data | OK_COMERCIAL para subset CC BY 4.0, atribución | Persistencia NWP no acreditada en baseline; README reporta NWP_SCHEMA_MISSING |
| CLMS | CONDICIONAL por producto/metadata | No hay conexión live acreditada |
| ERA5-Land / CERRA | CONDICIONAL; reanálisis histórico | No usar como observación actual ni forecast |
| Open-Meteo Free | BLOQUEADA comercial | Excluir del build comercial |
| Aramón | BLOQUEADA sin permiso escrito | Solo enlace externo; no ingesta |
| ERHIN series/telemetría | BLOQUEADA hasta licencia de producto | No usar como ground truth |
| CHE-SAIH | BLOQUEADA hasta licencia de exportación | No integrar series |
