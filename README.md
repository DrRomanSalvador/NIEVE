# NivoFormigal

Motor experimental de predicción probabilística pista por pista para Formigal y Panticosa. Aplicación gratuita, con API FastAPI, interfaz web, PostGIS y modo demo explícito.

> **Estado:** prototipo científico/operativo en desarrollo. Las salidas no son pronósticos oficiales ni deben utilizarse para abrir pistas, seguridad, rescate o decisiones de explotación. No existe aún calibración local ni validación retrospectiva.

## Inicio rápido

```bash
git clone https://github.com/DrRomanSalvador/NIEVE.git
cd NIEVE
cp .env.example .env
docker compose up --build
```

Abrir http://localhost:8000 y consultar http://localhost:8000/docs.

## Qué hace

- Cinco horizontes: 24 h, 48 h, 72 h, 7 d y 14 d.
- Balance simplificado de nieve equivalente en agua (SWE), precipitación sólida/líquida, fusión térmica y lluvia sobre nieve (ROS).
- Ensamble Monte Carlo reproducible y cuantiles P10/P50/P90.
- Continuidad física estimada por pista, con incertidumbre espacial explícita.
- Separación entre esquiabilidad física y estado de apertura operativa (desconocido si no hay fuente oficial).
- Modo demo etiquetado y proveedor Open-Meteo opcional.
- Persistencia PostgreSQL/PostGIS preparada para inventario georreferenciado.

## Arquitectura

```
backend/app/       API, dominio, proveedor meteo, motor probabilístico
backend/tests/     pruebas unitarias
frontend/          aplicación web estática
database/          esquema PostgreSQL/PostGIS y catálogo demo
```

## Fuentes y datos

El proveedor Open-Meteo utiliza coordenadas representativas y datos de predicción de su API. Es un proveedor de datos, no un modelo meteorológico independiente. No se afirma que haya ingestión de datos internos de Aramón, observaciones de estación, espesores medidos, geometrías GPS oficiales o estado de remontes/pistas. El inventario demo contiene trazados esquemáticos sintéticos; se identifican como tales.

## Interpretación

- **Esquiabilidad física:** estimación de continuidad del manto a lo largo del trazado y de condiciones térmicas/hídricas.
- **Apertura operativa:** decisión de la estación. Nunca se deduce automáticamente de la esquiabilidad física.
- **ROS:** lluvia líquida que alcanza un manto existente; el índice mostrado es un indicador de riesgo, no un modelo estratigráfico de estabilidad.
- **14 días:** horizonte de baja predictibilidad; incertidumbre creciente y salida orientativa.

## Configuración

Variables en `.env.example`. `DATA_MODE=demo` no requiere credenciales. Para datos externos: `DATA_MODE=open_meteo`.

## Validación pendiente

Antes de uso operativo hacen falta: inventario oficial completo de pistas y geometrías; series locales de temperatura, precipitación, viento, radiación y SWE; observaciones repetidas del manto; historial de apertura/cierre; control de calidad; backtesting por estación/sector/altitud; calibración probabilística (Brier/reliability/CRPS); validación temporal fuera de muestra y auditoría de sesgos.

## Licencia

MIT (provisional; revisar derechos de datos y cartografía antes de distribuir esos activos).
