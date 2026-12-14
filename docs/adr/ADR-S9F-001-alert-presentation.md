# ADR-S9F-001 — Alertas agrupadas y escala de presentación

- Estado: ACCEPTED_FOR_PRESENTATION_ONLY.
- Fecha: 2026-12-14.
- Alcance: S9f / D3, D6, D7.

## Agrupación
Los registros se agrupan por sector + tipo + horizonte. El evento muestra el número de pistas y un detalle desplegable con sus nombres. La pantalla Hoy presenta hasta cinco eventos de 24–72 h. Los horizontes 7 y 14 días se etiquetan como tendencia y se atenúan con el texto "previsión de largo plazo con poca fiabilidad".

## Escala visual
Cortes de presentación, no umbrales del motor:
- Muy alta: valor >= 0.80
- Alta: valor >= 0.65
- Media: valor >= 0.35
- Baja: valor < 0.35

Los valores >= 0.95 se presentan como ">=95 %"; no se representa "100 %". Estos cortes no modifican ROS_RISK, LOW_PHYSICAL_CONTINUITY ni severidad del contrato de alertas. Para `LOW_PHYSICAL_CONTINUITY`, la banda de prioridad se calcula sobre el complemento (1 − continuidad); la cifra mostrada conserva la probabilidad de continuidad y se rotula como tal. La etiqueta de banda es descriptiva, no una probabilidad de seguridad o apertura.

## Factores explicativos
El endpoint de predicción expone suma de lluvia prevista, horas con temperatura > 0 °C y tendencia de temperatura por horizonte, junto con fuente y hora de validez. El nivel de 0 °C no está solicitado por el adaptador meteorológico actual y la altitud individual de pista no está verificada: ambos se muestran como no disponibles. No se fabrican causas.

## Comparación de capturas
`GET /api/captures/comparison` lee las dos últimas capturas persistidas y sus resúmenes meteorológicos en una transacción PostgreSQL `READ ONLY`. No inicializa el esquema, no escribe y no genera una captura nueva. Si hay menos de dos capturas o la persistencia no está lista, devuelve estado no disponible.

## Ranking relativo
Cuando los valores de un mismo evento empatan dentro de tolerancia numérica exacta, el detalle usa una posición interna por sector y etiqueta "Comparativa interna". No se presenta como ranking de riesgo validado.
