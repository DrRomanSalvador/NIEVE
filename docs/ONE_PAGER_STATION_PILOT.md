# NivoFusion-Pyrenees — ficha de piloto para estaciones

**Posicionamiento:** prototipo experimental para explorar escenarios y evaluar datos en modo sombra.

## Qué aborda
Previsiones meteorológicas, partes de nieve, geometría de pistas y observaciones operativas tienen escalas, frecuencias y procedencias distintas. El prototipo presenta esas capas con trazabilidad y señala los datos ausentes.

## Qué hace
- Consulta previsiones horarias y conserva identidad de contenido y metadatos de captura.
- Calcula escenarios Monte Carlo en cinco horizontes discretos: 24 h, 48 h, 72 h, 7 días y 14 días.
- Presenta indicadores modelados de continuidad física y cribado de lluvia sobre nieve (ROS).
- Distingue datos sintéticos, previsión externa y observación sectorial.
- Expone procedencia, estado de disponibilidad y ausencias.

## Qué no hace
No es un predictor validado de apertura, transitabilidad o seguridad. No estima peligro de aludes ni estabilidad del manto. No sustituye al equipo de pistas, partes oficiales ni criterio profesional. No dispone de calibración independiente pista a pista, DEM integrado ni geometría GPS validada de todas las pistas.

## Estado real de producción — 13 diciembre 2026
El GET de /api/health consultado a las 18:59 UTC devolvió HTTP 200, persistence.state=ready y PostGIS 3.7.0. El mismo resultado indicó auto_init=true. Railway no tenía una variable PERSISTENCE_AUTO_INIT definida, por lo que seguía vigente el valor por defecto del código. Los logs registraron inicialización automática durante peticiones de producción; no fue una migración versionada ejecutada mediante production-migrate. También se observaron respuestas 503 en algunas peticiones de predicción; su causa ValueError está pendiente de diagnóstico. ready acredita disponibilidad técnica del esquema en ese momento, no validez científica.

## Piloto propuesto: 4–8 semanas
1. Preparar fuentes, permisos, unidades, geometrías y protocolo de calidad.
2. Ingerir datos en modo sombra, sin influir en decisiones operativas.
3. Comparar resultados con observaciones independientes y fechadas.
4. Evaluar cobertura, completitud, emparejamiento temporal, acuerdo, sesgo y error absoluto cuando las variables sean comparables.

## Entregables y aceptación
Inventario de fuentes y licencias; registro de capturas; informe de cobertura; análisis de discrepancias por sector y horizonte; informe final. Los umbrales se acuerdan antes del análisis. Sin datos independientes, el piloto solo puede evaluar funcionamiento técnico y trazabilidad, no validez científica.

## Requisitos para comenzar
La estación aporta geometrías autorizadas, observaciones fechadas con unidades y método, y registros operativos suficientes. Partes, fuentes y datos se usan conforme a sus licencias.

**BORRADOR COMERCIAL:** alcance, calendario, precio, responsables y condiciones quedan [POR_COMPLETAR_POR_PROPIETARIO]. Las condiciones del piloto y el aviso legal requieren revisión jurídica.
