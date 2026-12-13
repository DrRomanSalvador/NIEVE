import os
from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from .catalog import PISTES
from .weather import forecast
from .engine import simulate, HORIZONS, MODEL_VERSION\nfrom .ingestion import NormalizedObservation

app = FastAPI(title="NivoFormigal API", version=MODEL_VERSION,
              description="Experimental physical snow-continuity and rain-on-snow ensemble estimates.")
MODE = os.getenv("DATA_MODE", "demo")
RESORTS = {"formigal": (42.77, -0.36), "panticosa": (42.70, -0.28)}


def _piste(piste_id):
    p = next((x for x in PISTES if x.id == piste_id), None)
    if p is None:
        raise HTTPException(404, "Unknown piste id")
    return p


async def _weather(resort, mode):
    if mode not in ("demo", "open_meteo"):
        raise HTTPException(422, "mode must be demo or open_meteo")
    try:
        return await forecast(*RESORTS[resort], mode)
    except Exception as exc:
        raise HTTPException(502, "Weather provider error: " + type(exc).__name__)


def _result(p, wx):
    return simulate(p, wx, int(os.getenv("MONTE_CARLO_MEMBERS", "500")))


@app.get("/api/health")
def health():
    return {"status": "ok", "mode": MODE, "model_version": MODEL_VERSION,
            "pistes_seeded": len(PISTES), "warning": "experimental; not for operational decisions"}


@app.get("/api/metadata")
def metadata():
    return {
        "model_version": MODEL_VERSION,\n        "catalog_count": len(PISTES),
        "scope": ["formigal", "panticosa"],
        "catalog_provenance": {
            "names_and_difficulty": "Transcribed from the public Aramon snow report; verify against current operator publication.",
            "elevation": "Unverified broad sector proxies retained only as model inputs; not documented piste elevations.",
            "length": "not_available", "gps_geometry": "not_available"
        },
        "operational_status": "unknown_no_official_feed",
        "model_confidence": "low_unvalidated",
        "ingestion": "normalized_observation_contract_defined_no_external_observation_adapter_connected"
    }


@app.get("/api/sources")\ndef sources():\n    return {\n        "open_meteo": {"kind": "forecast", "status": "implemented", "url": "https://open-meteo.com/en/docs"},\n        "aramon_opening": {"kind": "operational_status", "status": "not_connected", "url": "https://www.aramon.com/formigal-panticosa/partes/parteNieve"},\n        "aemet": {"kind": "meteorological_observation_forecast", "status": "not_connected", "url": "https://opendata.aemet.es/"},\n        "saih": {"kind": "hydrometeorological_observation", "status": "not_connected", "url": "https://www.chebro.es/"},\n        "opening_history": {"kind": "historical_operational", "status": "not_connected", "url": None},\n        "snow_observations": {"kind": "local_snow_observation", "status": "not_connected", "url": None}\n    }\n\n\n@app.get("/api/stations")
def stations():
    return [
        {"id": "formigal", "name": "Formigal", "sectors": ["Sextas-Tres Hombres", "Izas-Sarrios", "Anayet", "Portalet"]},
        {"id": "panticosa", "name": "Panticosa", "sectors": ["Petrosos", "Sabocos"]}
    ]


@app.get("/api/pistes")
def pistes(resort: str | None = None, sector: str | None = None):
    rows = PISTES
    if resort:
        if resort.lower() not in RESORTS:
            raise HTTPException(422, "resort must be formigal or panticosa")
        rows = [p for p in rows if p.resort == resort.lower()]
    if sector:
        rows = [p for p in rows if p.sector.lower() == sector.lower()]
    return [{"id": p.id, "resort": p.resort, "sector": p.sector, "name": p.name,
             "difficulty": p.difficulty, "upper_m_approx": p.upper_m,
             "lower_m_approx": p.lower_m, "length_m_approx": p.length_m,
             "name_source": "Aramon public snow report transcription",
             "difficulty_source": "Aramon public snow report transcription",
             "elevation_status": "not_documented_for_individual_piste",\n             "model_altitude_proxy_status": "unverified_internal_proxy_not_for_display",
             "elevation_source": None,
             "geometry_status": "not_available", "geometry_source": None} for p in rows]


@app.get("/api/predictions/{piste_id}")
async def prediction(piste_id: str, mode: str | None = Query(default=None, pattern="^(demo|open_meteo)$")):
    p = _piste(piste_id)
    selected_mode = mode or MODE
    wx = await _weather(p.resort, selected_mode)
    return {"mode": selected_mode, "model": "NivoFusion-Pyrenees",
            "model_version": MODEL_VERSION,
            "forecast_provider": "Open-Meteo" if selected_mode == "open_meteo" else "synthetic_demo",
            "horizon_hours": HORIZONS, "result": _result(p, wx)}


@app.get("/api/predictions")
async def all_predictions(resort: str = Query(pattern="^(formigal|panticosa)$"),
                          mode: str | None = Query(default=None, pattern="^(demo|open_meteo)$")):
    selected_mode = mode or MODE
    wx = await _weather(resort, selected_mode)
    ps = [p for p in PISTES if p.resort == resort]
    return {"resort": resort, "mode": selected_mode, "model_version": MODEL_VERSION,
            "count": len(ps), "items": [_result(p, wx) for p in ps]}


@app.get("/api/alerts")
async def alerts(resort: str = Query(pattern="^(formigal|panticosa)$"),
                 mode: str | None = Query(default=None, pattern="^(demo|open_meteo)$")):
    selected_mode = mode or MODE
    wx = await _weather(resort, selected_mode)
    items = []
    for p in (x for x in PISTES if x.resort == resort):
        result = _result(p, wx)
        for horizon, values in result["horizons"].items():
            if values["ros_risk_probability"] >= 0.30:
                items.append({"piste_id": p.id, "piste": p.name, "sector": p.sector,
                              "horizon": horizon, "type": "ROS_RISK",
                              "value": values["ros_risk_probability"],
                              "severity": "high" if values["ros_risk_probability"] >= 0.60 else "moderate"})
            if values["physical_continuity_probability"] <= 0.35:
                items.append({"piste_id": p.id, "piste": p.name, "sector": p.sector,
                              "horizon": horizon, "type": "LOW_PHYSICAL_CONTINUITY",
                              "value": values["physical_continuity_probability"],
                              "severity": "high" if values["physical_continuity_probability"] <= 0.15 else "moderate"})
    return {"mode": selected_mode, "model_version": MODEL_VERSION, "count": len(items),
            "items": items, "notice": "Model-derived screening alerts only; not official station alerts."}


@app.get("/")
def index():
    return FileResponse(os.path.join(os.getenv("FRONTEND_DIR", "/app/frontend"), "index.html"))


app.mount("/static", StaticFiles(directory=os.getenv("FRONTEND_DIR", "/app/frontend")), name="static")
