# Especificación del modelo físico-estadístico y su calibración

**Estado:** diseño técnico normativo P1. No implica que el modelo esté entrenado, calibrado empíricamente o validado en Formigal/Panticosa.

## 1. Unidad espacial y temporal

- Unidad primaria: celda de terreno con soporte DEM explícito; derivación posterior a segmentos homogéneos de pista solo con geometría oficial autorizada.
- Cada unidad conserva área, elevación, pendiente, orientación, exposición, vegetación, máscara y calidad del DEM.
- La resolución efectiva no puede ser más fina que el dato de entrada dominante. Una rejilla de reanálisis de ~11 km no se convierte en observación de 20 m mediante downscaling sin validación.
- Estado diario como mínimo; subdiario cuando los forzantes horarios y observaciones lo permitan.
- Salidas: SWE (kg m-2 o mm w.e.), espesor (m), densidad (kg m-3), temperatura, agua líquida, cobertura y probabilidades de eventos definidos.

## 2. Modelo físico de estado

Representar el manto como capas k=1..K con estado x(k,t) = [SWE_ice, SWE_liquid, rho_bulk, temperatura, tamaño/estado de grano, albedo]. SWE_total de cada capa es SWE_ice + SWE_liquid; la fusión y recongelación solo transfieren masa entre ambas fases.

Balance de masa (SWE total = hielo + agua líquida):
SWE_total(t+dt) = SWE_total(t) + P_sólida + P_líquida - runoff - sublimación - evaporación + convergencia_neta_de_transporte_eólico_de_nieve.

La fusión (hielo→líquido) y la recongelación (líquido→hielo) son transferencias internas de fase y no crean ni destruyen SWE total. La precipitación líquida solo se retiene mientras la capacidad de almacenamiento/percolación lo permita; el drenaje/escorrentía sale del balance. La sublimación retira masa de hielo; la evaporación retira masa líquida. La redistribución eólica se representa como divergencia/convergencia de transporte de nieve sólida entre celdas, conservando masa a escala de dominio.

Balance energético, con signo positivo hacia el manto:
Qnet = (SW↓-SW↑) + (LW↓-LW↑) + Q_sensible + Q_latente + Q_conducción + Q_lluvia.

La energía positiva primero compensa el contenido frío del manto hasta 0 °C y después puede producir fusión: M = max(0, E_disponible - E_frío)/L_f, limitada por el hielo disponible. El enfriamiento puede recongelar agua líquida y libera calor latente; debe resolverse junto con el estado térmico y la retención de agua. La lluvia es forzante líquida y energética, no precipitación sólida. No se permite masa negativa.

Espesor:
H = SWE_total * densidad_agua / densidad_bulk
solo cuando SWE total y densidad bulk tengan soporte/modelo coherente y la definición de densidad incluya la fase líquida retenida. No estimar espesor a partir de NDSI/SCL/SAR.

Parametrizar y versionar: partición lluvia/nieve, densidad de nieve nueva, compactación, metamorfismo/albedo, fusión energética, retención/percolación, sublimación y redistribución eólica solo si hay observaciones que la identifiquen. Cada parámetro debe tener unidades, rango físico, prior y procedencia.

## 3. Forzantes y observaciones

- Temperatura, humedad, viento, presión, radiación, precipitación y nubosidad: NWP por ciclo/miembro y estaciones.
- Fase de precipitación: método versionado e incertidumbre explícita.
- Satélite óptico: fracción de nieve y máscaras de nube/sombra; asimilar como cobertura, nunca como SWE.
- SAR: estado superficial/humedad solo según producto y algoritmo documentados.
- ERA5-Land: contexto histórico/reanálisis y baseline; no se etiqueta como observación.
- DEM: topografía estática, no nieve.
- Estaciones/campañas: referencias puntuales con instrumento, unidad, coordenadas, fecha, QC y error.

## 4. Asimilación

1. QC y control temporal/espacial; preservar bruto y checksum.
2. Definir operador y=H(x)+epsilon distinto por variable: espesor/SWE puntual, cobertura FSC, temperatura y precipitación.
3. Especificar error de observación, correlación espacial y error representativo de escala.
4. Comparar EnKF/ensemble smoother para estado continuo con actualización bayesiana robusta; para cobertura categórica, likelihood Bernoulli/binomial.
5. No asimilar como independientes un producto satelital y derivados del mismo producto.
6. Registrar prior/posterior, innovación, peso, QC, método y versión. No asimilar observaciones fuera del soporte.

## 5. Calibración en dos niveles

### 5.1 Parámetros físicos

Calibrar en entrenamiento parámetros como umbral/gradiente de fase, densidad de nieve nueva, compactación, albedo y envejecimiento, fusión/transferencia energética, retención/percolación, sublimación y redistribución eólica cuando sea identificable.

Método: inferencia bayesiana jerárquica o búsqueda acotada con regularización. Optimizar objetivo multivariable ponderado por incertidumbre de observación. Inspeccionar identificabilidad y correlación de parámetros; fijar priors físicos antes del ajuste.

### 5.2 Corrección estadística residual

Aplicar sobre la salida física, sin sustituirla silenciosamente:
- Temperatura: corrección aditiva/GAM por banda de cota, orientación, estación y horizonte.
- Precipitación: ocurrencia separada de intensidad; hurdle model o distribución censurada y corrección no negativa.
- SWE/espesor: regresión jerárquica/GAM o quantile regression de residuales, condicionada por cota, aspecto, pendiente, régimen térmico, horizonte y estación.
- Probabilidad de pérdida/cambio de cobertura: isotónica PAVA o logistic recalibration en train.
- Intervalos: conformal prediction por grupos solo si los supuestos son defendibles; de otro modo reportar cobertura empírica por grupo y periodo, sin garantía.

El calibrador se ajusta solo en train. Umbrales de eventos, features e hiperparámetros se congelan antes del test.

## 6. Validación fuera de muestra y leakage

- Temporal: leave-one-season-out; reservar temporada final sin usarla para selección.
- Espacial: leave-one-station/sector-out o spatial block CV; no repartir puntos cercanos de la misma campaña entre train y test.
- Combinada: evaluación externa en temporada y estación no usadas durante ajuste.
- Nested CV: inner folds para selección, outer folds para generalización.
- Agrupar por tormenta/evento y ciclo NWP para evitar fuga por miembros/ciclos correlacionados.
- Escenas y píxeles de la misma adquisición/tile/evento permanecen en el mismo fold.
- No interpolar ni completar etiquetas del test usando el propio test.
- Persistir manifiesto, IDs, fechas, geometrías, exclusiones, hashes y código exacto.

## 7. Benchmarks y métricas

Comparar contra persistencia, climatología, ERA5-Land, cada NWP sin calibrar, modelo físico sin asimilación y modelo físico completo con ablaciones.

- Continuas: bias, MAE, RMSE, mediana del error absoluto y CRPS.
- Probabilísticas: Brier, Brier skill vs climatología, log score, reliability diagram y ECE.
- Distribuciones: CRPS, pinball loss y cobertura/ancho de P10-P90 y P05-P95.
- Cobertura satelital: IoU, F1, precision/recall y error de fracción sobre píxeles válidos; excluir nubes/sombras.
- Eventos: POD/recall, FAR, CSI, frequency bias y lead time; umbral definido antes del test.
- Reportar N, missingness, cobertura espacio-temporal, incertidumbre y baseline.

## 8. Suficiencia y abstención

No calibrar por estrato cuando falten casos independientes, clases positivas/negativas, coincidencia de variable/unidad/tiempo/soporte, o cuando el estrato esté fuera del dominio de entrenamiento. Datos stale, degradados o sin licencia no se usan como si fueran actuales.

Cada salida debe incluir estimate_status, observation_support, forecast_cycle, lead_time, model_version, calibration_version, uncertainty, data_age, coverage_fraction y abstention_reason. No reemplazar ausencias por cero.

## 9. Puertas de aceptación

- DESIGNED: especificación versionada.
- IMPLEMENTED: código y tests de contratos con fixtures.
- DATA_READY: dataset real, licenciado, QC y suficiente.
- CALIBRATED: parámetros/calibradores ajustados solo con train y artefactos reproducibles.
- OOS_EVALUATED: test temporal y espacial congelado ejecutado.
- VALIDATED_FOR_SCOPE: criterios preregistrados superados en población/variable/horizonte declarados.
- OPERATIONAL: monitorización, fallback, SLA, aprobación operativa y gestión de cambios.

No saltar estados. Calibrar una variable no valida las demás; validar estaciones no valida automáticamente todas las pistas. Validar cobertura satelital no valida espesor/SWE.

## 10. Artefactos reproducibles

Guardar dataset manifest y hashes, registro de licencias, QC report, split manifest, priors, configuración/version solver, calibrator artifact, predicciones baseline, predicciones OOS, métricas por grupo, reliability/coverage plots, SHA del código, entorno y hash del informe.


## 11. Referencias regionales públicas que deben entrar en el hindcast

- **ERHIN campo:** 113 pértigas y 11 telenivómetros en Pirineos. Las pértigas aportan mediciones de espesor/densidad por campañas estacionales; los telenivómetros aportan temperatura, precipitación y densidad. Son puntos, no transectos completos de pista.
- **ASTER/VAFN MITECO:** modelo hidrológico pluviométrico-nival distribuido por celdas que considera pendiente, orientación y cubierta vegetal; calcula evolución diaria de SWE y caudales de fusión. Debe utilizarse como benchmark regional y como referencia de consistencia, no como observación independiente del manto.
- **Informes ERHIN:** series y comparativas semanales por cuenca/subcuenca, con teledetección de cobertura y cota de nieve desde temporada 2021–22. Las variables VAFN se estiman con campañas y modelización; no usarlas como verdad de campo.
- **CLMS SWE V2:** SWE diario y varianza (VAR), 5 km, 2024–presente; producto gratuito para cualquier uso según documentación CDSE. Mantener VAR como incertidumbre del producto. V1 cubre 2006–2024 y no se debe concatenar sin análisis de homogeneidad entre versiones.

La asimilación de SWE CLMS y ASTER debe declarar dependencia de fuentes. Si se usa uno de estos productos para inicializar/forzar el modelo, no puede reutilizarse como único ground truth para evaluar ese mismo pronóstico. Reservar observaciones de campo no asimiladas para la evaluación externa.


## 13. Observaciones de campo con coordenadas y etiquetas operativas

- SAIH Ebro N003 Canal Roya: UTM 30 X=708659.6, Y=4740540.9, Z=1971 m; señales de altura de nieve y SWE, además de temperatura y presión.
- SAIH Ebro N004 Bachimaña: UTM 30 X=727281.8, Y=4741345.0, Z=2220 m; señales de altura de nieve y SWE, además de temperatura y presión.
- El portal SAIH ofrece estadísticas diarias/mensuales/anuales y datos quinceminutales de los últimos 365 días. El tiempo real es provisional hasta revisión; conservar el estado de validación y no mezclar con históricos aprobados sin QC.
- ERHIN 2013/14 aporta 44 registros en 22 sitios y dos fechas; 38 MEASURED y 6 UNREAD. La tabla no contiene coordenadas. No se debe fabricar una georreferenciación a partir del topónimo.
- El estado de apertura/cierre publicado por Aramón es un resultado operativo separado. No se asimila como espesor, SWE, estabilidad o seguridad. El espesor publicado es sectorial/agregado.
