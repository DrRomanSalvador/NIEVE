# NivoFusion-Pyrenees — oferta de piloto técnico

## 1. El problema: datos que no comparten contexto
Previsiones, partes de nieve, geometrías y observaciones operativas tienen procedencias, escalas y frecuencias distintas. Una cifra sin fecha, unidad, cobertura o fuente no basta para una evaluación técnica.

**Propuesta:** reunir los datos disponibles y mostrar su procedencia, estado y ausencias en un mismo flujo de evaluación.

## 2. Qué es NIEVE
NivoFusion-Pyrenees es un visor y motor experimental para explorar escenarios meteorológicos y físicos simplificados en Formigal y Panticosa. La oferta actual es un piloto de evaluación técnica en modo sombra, no un sistema operativo de estación.

## 3. Qué recibe la estación
- Inventario de fuentes, licencias, unidades y cobertura.
- Visor de escenarios con cinco horizontes discretos.
- Registro de snapshots y capturas meteorológicas.
- Revisión de geometrías y observaciones autorizadas.
- Informe de cobertura, calidad, ausencias y discrepancias.
- Protocolo propuesto para una comparación independiente posterior.

## 4. Cómo funciona el piloto
1. Definir estación, zona, responsables y datos.
2. Verificar permisos, licencias, unidades y timestamps.
3. Integrar únicamente fuentes autorizadas.
4. Ejecutar en modo sombra y registrar incidencias.
5. Comparar con observaciones independientes cuando sean realmente comparables.
6. Entregar un informe técnico reproducible.

## 5. Trazabilidad y lectura correcta
Cada snapshot meteorológico utiliza una identidad SHA-256 canónica y cada captura tiene un identificador separado. La interfaz distingue procedencia, antigüedad y estados de disponibilidad.

La trazabilidad no demuestra la calidad del proveedor ni la validez científica del modelo. Los cuantiles del ensemble expresan dispersión modelada; no son intervalos calibrados.

## 6. Datos y licencias
La API gratuita de Open-Meteo es para uso no comercial. Un servicio remunerado requiere su plan comercial o una fuente alternativa con derechos adecuados. OpenStreetMap se usa bajo ODbL con atribución. Los datos Sentinel de Copernicus tienen acceso abierto bajo su aviso legal; el contenido del portal puede tener condiciones diferentes.

La estación aporta o autoriza los datos operativos y observaciones. No se incorpora una fuente hasta comprobar licencia, acceso, esquema y atribución.

## 7. Límites y exclusiones
No es un predictor validado de apertura, tránsito o seguridad. No estima peligro de aludes ni estabilidad del manto. No automatiza apertura/cierre ni controla remontes. No hay calibración independiente pista a pista ni backtest externo con observaciones independientes.

## 8. Propuesta comercial
Piloto técnico de 4–8 semanas, con alcance y criterios de aceptación definidos por escrito. Presupuesto individual según estación, datos, integraciones, soporte y entregables; no existe una tarifa aprobada en el repositorio.

La contratación requiere datos autorizados, fuente meteorológica con derechos comerciales, acuerdo cumplimentado y revisión jurídica. Las salidas permanecen en modo sombra y no intervienen en decisiones operativas.
