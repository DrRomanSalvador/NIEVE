# Estado del paquete comercial

**Estado: NO GENERADO / NO VERIFICADO.**

En esta ejecución no se ha creado un ZIP, no se ha extraído ningún ZIP y no existe evidencia SHA-256 de un artefacto comercial.

## Bloqueos conocidos

- El runtime de la rama contiene una ruta de forecast basada en Open-Meteo en `backend/app/weather.py`; excluir únicamente documentación o una entrada de catálogo no basta para producir un paquete funcional libre de esa dependencia.
- El módulo ECMWF `backend/app/ecmwf_open_data.py` declara que sus descargas no alimentan el motor de nieve. En el código consultado, los pasos deterministas configurados son 6, 12, 24, 48, 72, 96 y 120 horas; el ensemble consultado usa paso de 24 horas. Esto no acredita 15 días a intervalos de 6 horas.
- No se ha demostrado una alternativa WeatherProvider integrada que cubra ambas estaciones y el horizonte pedido sin depender del endpoint gratuito excluido.
- El README del repositorio advierte que el build de la rama no está certificado para distribución comercial y que la versión desplegada no es comercialmente autorizada.
- La ejecución CI consultada para el commit `a6efaa729874532a0fa8d09f803fd9a20ecd3139` aparece como `failure`; no se dispone de jobs/logs de ese run mediante la conexión consultada.

## Condición de salida

El ZIP solo se puede generar tras disponer de un runtime funcional sin la dependencia excluida, una allowlist revisada, tests, inspección del contenido extraído y búsqueda de términos/endpoints prohibidos con cero coincidencias. El artefacto debe llevar SHA-256 y un manifiesto de contenido.

No se declara `COMMERCIAL_BUILD_PROOF.md` ni un hash de ZIP hasta que el artefacto exista y se haya verificado.
