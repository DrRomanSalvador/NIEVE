# ADR-001: Gate de admisión de capas de Fase 5

- Estado: ACEPTADA
- Fecha: 2026-12-13
- Contexto: los candidatos públicos pueden aportar geometría, terreno, meteorología o cobertura satelital, pero su disponibilidad en un catálogo no demuestra descarga, cobertura local ni aptitud científica.
- Decisión: ninguna capa se incorpora al motor por descubrimiento de catálogo o descarga aislada. El manifiesto distingue NO_INTEGRADA, DESCARGADA, VERIFICADA y RECHAZADA. VERIFICADA exige asset descargado, checksum, CRS, cobertura del punto de referencia y geometría de estación, licencia y calidad documentadas.
- Alternativas descartadas: promover productos por HTTP 200; tratar DSM como MDT; usar reanálisis como medida de campo; imputar valores ausentes; derivar espesor/densidad/agua líquida por pista desde satélite o DEM.
- Consecuencias: la cobertura del prototipo permanece limitada hasta disponer de archivos y controles verificables. El backtest no se ejecuta si no hay pares históricos reproducibles. Ningún resultado MODELADO se etiqueta como precisión operativa.
