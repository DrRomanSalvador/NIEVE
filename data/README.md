# Datos de Fase 5

MANIFEST.yaml es el registro de fuentes. Todo dataset comienza como NO_INTEGRADA. Los ficheros descargados por CI se conservan como artefactos del run, no se incorporan automáticamente a main.

Un estado VERIFICADA exige descarga real, SHA-256, CRS leído del propio producto y cobertura comprobada sobre el punto de referencia 42.77, -0.36. Una búsqueda de catálogo, un bbox aproximado o un endpoint HTTP 200 no cumplen esos requisitos.

Los ficheros de campo de la estación no se generan en este repositorio. Los datos ausentes permanecen ausentes; no se interpolan series por pista.
