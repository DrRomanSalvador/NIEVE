# NIEVE — nota técnica para Grupo Aramón

## Qué es

NIEVE (NivoFusion Pyrenees) es una plataforma de software en desarrollo para consolidar información meteorológica, nivológica y satelital con procedencia, calidad y frescura explícitas en el ámbito Formigal–Panticosa.

## Estado verificable al 19-12-2026

- Railway ejecuta el SHA `280ce77601d9e4aaab37ad70ed7f040da4445abc` en estado SUCCESS.
- CI de ese SHA: backend tests, PostgreSQL integration, PostGIS integration, W42 y free-execution policy en SUCCESS.
- Governance y browser E2E en FAILURE; el job E2E registró 116 passed, 18 failed y 46 skipped. El upload de artefactos no pudo completarse por cuota de almacenamiento.
- El motor no dispone de validación independiente suficiente para pronosticar espesor/SWE/ROS.
- Aramón no se ingiere ni redistribuye sin permiso escrito. En el estado actual solo cabe enlazar el parte oficial.
- Open-Meteo Free está excluido del build comercial.

## Piloto propuesto

Ámbito: Formigal y Panticosa. Duración objetivo: 8 semanas. Precio objetivo interno: **9.500–12.500 € + IVA**, sujeto a alcance, derechos, datos, pruebas y aceptación. No es oferta firme.

Entregables condicionados: panel de fuentes autorizadas, conectores que superen gates de licencia y ejecución, exportación CSV/PDF probada, health check, medición de cobertura/frescura y backtest temporal solo con datos independientes autorizados.

## Requisitos para iniciar

1. Reunión técnica para concretar variables, cobertura y criterios de aceptación.
2. Confirmación escrita de derechos sobre los datos del operador que se quieran integrar.
3. Entrega de series históricas con timestamps, unidades, QC y autorización de uso para validación.
4. Cierre de CI E2E/governance y verificación del producto sobre el SHA candidato.

NIEVE no es un sistema oficial de apertura, seguridad, avalanchas ni condiciones de pista. No se afirma skill predictivo ni ahorro económico antes de medirlos.
