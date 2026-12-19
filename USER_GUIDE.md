# NIEVE — guía de usuario LIVE-ARAMON

## Estado y alcance
La interfaz existente de NIEVE es una herramienta experimental de apoyo a decisiones. Este documento define cómo operar el piloto Formigal/Panticosa cuando sus puertas estén habilitadas; no afirma que todas las funciones estén desplegadas.

## Lectura del panel
- Separar Formigal y Panticosa en cada vista.
- Cada tarjeta debe identificar fuente, licencia, cobertura, frecuencia, última publicación y última captura.
- Mostrar por separado: parte oficial, estado de pistas, remontes, webcams, nieve observada, meteorología observada y previsión.
- Si el dato no está autorizado o no se ha descargado: mostrar «Fuente no disponible para integración» y el enlace oficial.
- Si se muestra un último dato conocido, mostrar «DESACTUALIZADO» y su fecha original.
- «Sin datos» nunca significa «sin nieve», «cerrado» ni «sin riesgo».

## Fuentes habilitadas y límites
- AEMET: predicción regional diaria y observaciones explícitas de estación. No atribuir una estación a una pista.
- ECMWF: solo cuando la persistencia de los ciclos y valores se confirme en PostgreSQL.
- Aramón: enlace oficial a parte, pistas, remontes y webcams hasta autorización comercial.
- Sentinel/CLMS: cobertura/estado superficial con fecha de adquisición y QA; no espesor ni estado de apertura.
- Open-Meteo Free: no usar en un piloto comercial.
- ERHIN/SAIH: contexto histórico/puntual solo con términos y cobertura por producto.

## Exportaciones
La exportación de datos del piloto deberá incluir CSV con procedencia por fila. El PDF deberá indicar fecha de generación, fuentes, cobertura, datos stale, licencias y limitaciones. No se afirma que la exportación PDF del panel esté disponible hasta probar un fichero real.

## Alertas
No actuar sobre una alerta sin revisar su fuente, fecha, periodo de validez, cobertura y estado. Una alerta contextual de lluvia/temperatura no es un aviso de seguridad ni una decisión de apertura.

## Incidencias
Registrar endpoint, hora UTC, fuente, error, hash de payload si existe, estado anterior y fallback utilizado. No copiar secretos ni tokens en incidencias.
