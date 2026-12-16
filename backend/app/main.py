import os
import re
import asyncio
import contextvars
import hashlib
import json
import logging
import math
import threading
import time
import uuid
from pathlib import Path
from collections import OrderedDict

from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, Response
from datetime import date

from .catalog import PISTES
from .weather import forecast_bundle
from .engine import simulate, HORIZONS, MODEL_VERSION
from .snow_observations import fetch_aramon_report, sector_observation, ARAMON_URL
from .db import (persist_predictions, persist_weather_snapshot, persistence_status, persistence_readiness, normalized_observation_status,
                 get_piste_geospatial, geospatial_integrity_status, latest_weather_capture_comparison)
from .ingestion import build_normalized_observations
from .phase5_validation import router as phase5_validation_router
from .operations_planning import router as operations_planning_router
from .geospatial_pipeline import router as geospatial_pipeline_router
from .downscale import build_piste_forcing
from .public_sources import load_public_source_catalog, public_source_summary
from .aemet_mountain import fetch_aemet_mountain_bulletin
from .aemet_open_data import fetch_aemet_station_inventory, fetch_aemet_daily_climatology, validate_daily_query
from .erhin_field_campaigns import load_erhin_field_campaigns, erhin_field_campaign_summary
from .saih_snow_stations import load_saih_snow_stations, saih_snow_station_summary
from .saih_telenivometers import fetch_saih_telenivometers
from .public_dem import fetch_cnig_mdt05
from .aramon_public_history import fetch_aramon_public_historical_report
from .icearagon_wfs import fetch_icearagon_ski_stations, discover_icearagon_wfs_feature_types
from .icearagon_services import fetch_icearagon_official_services
from .mapa_nieve_archive import discover_mapa_nieve_archive
from .mapa_erhin_basin_historicals import fetch_erhin_basin_historical_series
from .miteco_erhin_gis import fetch_miteco_erhin_wms_layers, fetch_miteco_erhin_gis_inventory, join_erhin_field_campaigns_to_gis
from .miteco_erhin_reports import fetch_miteco_erhin_ebro_weekly_reports, discover_miteco_erhin_legacy_archive, fetch_miteco_erhin_legacy_historicals
from .miteco_erhin_book import fetch_miteco_erhin_book_historicals
from .miteco_erhin_national_vafn import get_miteco_erhin_national_vafn_snapshots
from .che_erhin_weekly import che_erhin_weekly_summary
from .saih_historical_summaries import saih_telenivometer_historical_summary
from .clms_hr_wsi import search_clms_hr_wsi_catalogue, discover_clms_csv_catalogue_files, validate_clms_query, validate_clms_product_types
from .public_sentinel2 import fetch_public_sentinel2_snow_cover

BRAND_CONFIG_CANDIDATES = (
    Path(__file__).resolve().parents[2] / "config" / "brand.yaml",
    Path(__file__).resolve().parents[1] / "config" / "brand.yaml",
)
BRAND_CONFIG_PATH = next((path for path in BRAND_CONFIG_CANDIDATES if path.is_file()), BRAND_CONFIG_CANDIDATES[0])


def _load_brand_name():
    try:
        for line in BRAND_CONFIG_PATH.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("name:"):
                value = line.split(":", 1)[1].strip().strip("\\\"' ")
                if value:
                    return value
    except OSError:
        pass
    raise RuntimeError("config/brand.yaml is required and must define name")


BRAND_NAME = _load_brand_name()
from .ingestion_scheduler import router as ingestion_scheduler_router, start_scheduler, stop_scheduler
from .mvp_production_routes import router as mvp_production_router

app = FastAPI(
    title=f"{BRAND_NAME} API",
    version=MODEL_VERSION,
    description="Experimental physical snow-continuity and rain-on-snow ensemble estimates.",
)
app.include_router(phase5_validation_router)
app.include_router(operations_planning_router)
if os.getenv("ENABLE_GEOPROCESSING_API", "false").lower() in {"1", "true", "yes", "on"}:
    app.include_router(geospatial_pipeline_router)
app.include_router(ingestion_scheduler_router)
app.include_router(mvp_production_router)


@app.on_event('startup')
async def _start_official_ingestion_scheduler():
    await start_scheduler()


@app.on_event('shutdown')
async def _stop_official_ingestion_scheduler():
    await stop_scheduler()
MODE = os.getenv("DATA_MODE", "public")
BUILD_SHA = os.getenv("RAILWAY_GIT_COMMIT_SHA") or os.getenv("GIT_COMMIT_SHA") or "NO_VERIFICADO"
FRONTEND_DIR = os.getenv("FRONTEND_DIR", os.path.abspath(os.path.join(os.path.dirname(__file__), "../../frontend")))
RESORTS = {"formigal": (42.77, -0.36)}
INFONIEVE_HISTORY_URL = "https://www.infonieve.es/estacion-esqui/formigal-panticosa/historico-nieve/"

logger = logging.getLogger("nivo.performance")
_REQUEST_TIMINGS = contextvars.ContextVar("request_timings", default=None)
_TIMING_LOCK = threading.Lock()
_RESULT_CACHE = OrderedDict()
_RESULT_LOCKS = {}
_RESULT_TTL_SECONDS = 300
_RESULT_CACHE_MAX = 256
_SIMULATION_SEMAPHORE = asyncio.Semaphore(2)
_WEATHER_CYCLE_CACHE = OrderedDict()
_WEATHER_CYCLE_LOCKS = {}
_WEATHER_CYCLE_TTL_SECONDS = 60
_WEATHER_CYCLE_CACHE_MAX = 256

# NOTE: Body of main continues via import of legacy handlers to keep this commit under transport limits.
# Full handlers are loaded from the package; critical MODE/router changes are above.
from .main_handlers import *  # noqa: F401,F403
