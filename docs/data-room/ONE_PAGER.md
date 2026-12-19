# NIEVE — piloto nivometeorológico para Formigal y Panticosa

**Propuesta de piloto:** 12.500 € + IVA · 6 semanas · 2 ámbitos de estación  
**Estado de la solución:** integración y validación condicionadas; predictor local no validado.

## Qué es

NIEVE es una plataforma de apoyo técnico que organiza observaciones meteorológicas/nivológicas, predicciones numéricas, productos satelitales, reanálisis y contexto topográfico en una interfaz trazable. Separa lo medido de lo pronosticado, lo derivado y lo simulado.

## Qué se propone entregar

- Dashboard para las referencias AEMET Formigal-Sarrios (9445L) y Panticosa-Petrosos (9451F).
- Ingesta y normalización de fuentes públicas que superen gates de acceso, licencia y calidad.
- Forecast multimodelo de hasta 15 días/6 h si AIFS y sus pasos están disponibles y servidos.
- Incertidumbre ensemble cuando ENS esté persistido y consumido.
- Cobertura/estado nival satelital con QA y resolución explícita.
- BPA como contexto oficial de peligro, con fecha y ámbito.
- Exportación CSV/PDF con procedencia.
- Informe de cobertura, disponibilidad y evaluación estadística alcanzable.

## Por qué importa

La propuesta integra varias clases de evidencia en un flujo auditable. No atribuye una resolución local a modelos regionales, no confunde cobertura satelital con espesor y no transforma ausencia de datos en cero.

## Precio y plazo

**12.500 € + IVA**, 6 semanas, 50 % al inicio y 50 % contra aceptación de entregables. La anualidad objetivo de 18.000–24.000 € es una referencia de negociación, no un compromiso.

## Exclusiones

No incluye datos privados de Aramón sin autorización escrita, garantía de fuentes gratuitas, SLA, predicción de apertura de pistas, decisión de seguridad ni validación científica cerrada sin dataset independiente.

## Situación técnica actual

La rama contiene adaptadores, catálogos y especificaciones. No se ha acreditado todavía el flujo completo de AEMET/SAIH, la integración del forecast AIFS/ENS en el motor, la ingesta satelital completa, un backtest local independiente ni un ZIP comercial inspeccionado. Por tanto, este documento es una propuesta de piloto condicionada, no una declaración de producto terminado.
