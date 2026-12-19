# DATA_OWNER_ACTIONS — solicitudes necesarias para desbloquear NIEVE

**Estado:** NO-GO. No hay un dataset histórico bruto independiente, alineado y con licencia de uso comercial acreditada. No se solicitan datos de Aramón para redistribuirlos: se solicita permiso limitado para evaluación/modelado y para comercializar resultados derivados.

## 1. MITECO — ERHIN

**Solicitud exacta**

Solicito acceso a la serie histórica original disponible de mediciones nivológicas ERHIN para las cuencas y emplazamientos que cubran el entorno de Formigal–Panticosa (Alto Gállego), incluyendo todas las campañas y estaciones disponibles, en formato estructurado original (CSV, XLSX, NetCDF o equivalente; no solo informes PDF).

Para cada observación, solicito: identificador estable de estación/emplazamiento; coordenadas y sistema de referencia; cota; fecha y hora de medición con zona horaria; variable medida (espesor, densidad, SWE/equivalente en agua, precipitación u otras); valor; unidad; método e instrumento (pértiga, telenivómetro, sondeo/campaña); código de calidad; indicador y motivo de dato ausente; fecha de revisión; y metadatos de calibración/mantenimiento disponibles. Solicito también el catálogo de estaciones, diccionario de variables, documentación metodológica, historial de cambios y cobertura temporal completa disponible.

Confirmen por escrito si se autoriza: (a) descarga y almacenamiento de los ficheros originales; (b) uso para investigación, entrenamiento y evaluación retrospectiva de un modelo; (c) uso comercial del modelo y de métricas/resultados derivados; (d) publicación de métricas agregadas y gráficos sin redistribuir los datos originales; y (e) conservación de copias de auditoría. Indiquen licencia exacta, atribución obligatoria, restricciones de redistribución, derechos de terceros y cualquier condición por producto o campaña.

## 2. Confederación Hidrográfica del Ebro — CHE-SAIH

**Solicitud exacta**

Solicito el inventario de estaciones SAIH de la cuenca del Alto Gállego y áreas hidrológicamente pertinentes para Formigal y Panticosa, con identificador, coordenadas, cota, sensor, variable, unidad, resolución temporal, periodo disponible y estado operativo.

Para las estaciones que dispongan de ellas, solicito las series brutas originales y continuas (no únicamente agregados diarios/mensuales/anuales) de espesor de nieve, SWE/equivalente en agua, densidad, precipitación, temperatura, viento, radiación, nivel/caudal y variables relacionadas; con marca temporal, zona horaria, flags de calidad, códigos de ausencia, incidencias, mantenimiento, calibración y metadatos. Solicito cobertura completa disponible, preferiblemente en CSV, JSON, XML o NetCDF, junto con diccionario de datos y documentación de los sensores.

Confirmen expresamente si se permite almacenar y procesar las series, usarlas para entrenamiento y backtest de un producto predictivo, comercializar el modelo y sus resultados derivados, y mostrar estadísticas agregadas. Especifiquen licencia aplicable, atribución, límites de cuota, retención, redistribución y condiciones de acceso/API. Si no se permite el uso comercial, indiquen si se permite al menos la validación científica no comercial.

## 3. Aramón — Formigal y Panticosa

**Solicitud exacta**

Solicito, para al menos tres temporadas hidrológicas completas consecutivas (dos para entrenamiento y una temporada posterior independiente para evaluación), un extracto histórico de Formigal y Panticosa en formato CSV/JSON, con granularidad original y sin datos personales.

Para cada estación/sector/pista y fecha/hora, solicito cuando exista: identificador estable y geometría/coordenadas autorizadas; cota; espesor de nieve medido y método de medición; densidad/SWE si se mide; precipitación y temperatura observadas; nieve producida (fecha, duración y volumen si se registra); intervenciones de pisado/compactación; estado de apertura/cierre de cada pista y remontes con timestamp y motivo; incidencias meteorológicas/nivológicas; y registros de eventos ROS u otros eventos de seguridad con etiquetas y protocolo de confirmación. Solicito el diccionario de campos, reglas de calidad, zona horaria, frecuencia, historial de correcciones y denominadores completos de pistas/remontes por temporada.

Confirmen por escrito una licencia/permiso que autorice el uso de los datos para entrenamiento, evaluación y mejora del modelo, almacenamiento durante el piloto, generación y comercialización de predicciones/resultados derivados para el ámbito contratado, y publicación de métricas agregadas. Aclaren expresamente qué datos pueden mostrarse al cliente, cuáles deben permanecer confidenciales, si pueden redistribuirse y qué atribución o revisión previa se exige. El permiso para usar resultados derivados no debe interpretarse como permiso para redistribuir partes, mapas, geometrías, imágenes, webcams o datos originales de Aramón.

## Criterios de recepción y aceptación

- Tres temporadas completas o la totalidad disponible, con al menos dos temporadas anteriores y una posterior no vista para el holdout.
- Observaciones reales identificables y separadas de reanálisis, satélite y predicciones.
- Ficheros originales, checksums SHA-256, URL/canal de entrega, fecha de recepción, licencia y metadatos.
- Ausencias codificadas como missing, nunca como cero.
- Permiso escrito que cubra el uso concreto previsto. “Acceso público”, “uso interno” o “uso para investigación” no se considerarán autorización comercial.
- Si solo se autoriza validación no comercial, el backtest científico podrá ejecutarse con esa restricción, pero la decisión comercial seguirá siendo NO-GO.

No se solicitarán credenciales por correo ni se incorporarán datos protegidos a Git público.