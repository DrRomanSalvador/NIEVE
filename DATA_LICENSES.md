# Registro de licencias y derechos de datos — NIEVE

**Corte:** 2026-12-19. El acceso público a una fuente no implica por sí mismo derecho de reutilización comercial, redistribución o almacenamiento. Cada producto debe superar revisión de licencia, términos, atribución, cuota y cobertura antes de activarse.

| Fuente/producto | Licencia / situación conocida | Cobertura y uso | Estado para piloto |
|---|---|---|---|
| ECMWF Open Data IFS/AIFS/ENS | CC BY 4.0 según documentación registrada en el proyecto; exige atribución y disclaimer | Forecast meteorológico GRIB; ciclos y variables concretos; no es observación nivológica ni profundidad medida | **Candidato**; persistencia/adaptador en producción incompletos según README |
| MITECO cartografía ERHIN | Página de cartografía permite reutilización gratuita con atribución; excluir derechos de terceros | Inventario cartográfico nacional; no contiene por sí mismo observaciones | **Candidato para cartografía**, no para series |
| MITECO informes ERHIN / ASTER-VAFN | Aviso de reutilización con cita, sujeto a derechos de terceros; ASTER/VAFN es salida modelada | Informes regionales/cuenca; no ground truth de pista | **Condicional**; documentos adquiridos no extraídos a series |
| AEMET OpenData | Marco de reutilización de información pública; preservar significado técnico y atribuir AEMET; verificar condiciones de producto/endpoints | Observaciones puntuales de estación; acceso API requiere clave; cobertura temporal limitada por endpoint | **Condicional**; no configurado en producción |
| Copernicus Sentinel | Datos Sentinel de uso abierto con atribución conforme a licencia aplicable | Cobertura satelital; nubes/sombras y resolución limitan; no mide directamente espesor | **Candidato**; validar producto/metadata y cadena de derechos |
| Copernicus CLMS | Política de datos abiertos/producto y atribución; comprobar términos específicos | FSC/GFSC/SWE en resoluciones regionales; producto derivado, no observación de campo | **Condicional** por producto |
| Copernicus ERA5-Land | Licencia Copernicus y términos CDS; atribución requerida | Reanálisis horario, rejilla aproximada 9 km; modelado | **Candidato**; descarga/credenciales pendientes |
| Météo-France Open Data | Etalab Open Licence 2.0 según registro del proyecto; atribución requerida | Producto concreto debe verificarse y descargarse | **Candidato**; no integrado |
| Open-Meteo gratuito | Condición de uso no comercial indicada en documentación del proyecto | Endpoint gratuito | **NO APTO para piloto comercial** |
| Open-Meteo comercial | Requiere plan comercial y endpoint/clave autorizados | Solo tras verificar suscripción y condiciones | **NO CONFIGURADO / no activar** |
| Parte oficial Aramón | Derechos de reutilización comercial no confirmados | No copiar, almacenar ni redistribuir sin autorización escrita | **EXCLUIDO hasta autorización** |
| Datos históricos del operador | Titularidad/licencia y alcance contractual a acordar por escrito | Una estación/sector, una temporada; tratamiento limitado al piloto | **PENDIENTE DE RECEPCIÓN Y AUTORIZACIÓN** |
| Datos SAIH/CHE | Condiciones específicas de reutilización no verificadas en el registro | Series de estación; resúmenes no equivalen a datos brutos completos | **NO APTO hasta verificación** |

## Reglas
- Conservar fuente, URL, versión, fecha de adquisición, fecha válida, licencia, atribución, checksum, transformación y limitaciones.
- No publicar datos del cliente ni entregarlos a terceros sin autorización contractual.
- No activar Open-Meteo comercial sin prueba del plan/clave. No exponer claves al cliente ni al navegador.
- No utilizar el parte de Aramón sin autorización comercial escrita.
- Resolver licencias de cada capa y mosaico cartográfico por separado.
- Este documento es un inventario técnico, no asesoramiento jurídico ni una opinión legal definitiva.
