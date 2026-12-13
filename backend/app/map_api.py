"""Fail-closed map API contract.

No geometry or sector series is fabricated here. Until an approved dataset is
integrated, endpoints return valid empty GeoJSON collections with an explicit
reason and provenance contract.
"""
from typing import Literal
import os

from fastapi import APIRouter, Query

router = APIRouter(prefix="/api/v1/map", tags=["map"])

HORIZONS = ("24h", "48h", "72h", "7d", "14d")
EVIDENCE_CLASSES = (
    "MODELADO",
    "SATELITE",
    "MEDIDA_ESTACION_PUBLICA",
    "MEDIDA_ESTACION_CLIENTE",
    "OSM",
    "FIXTURE",
)
DISCLAIMER = (
    "Información experimental de cribado. No constituye una observación oficial "
    "de la estación ni una instrucción operativa. Comprueba los canales oficiales."
)
FEATURE_PROVENANCE_FIELDS = (
    "provenance",
    "license",
    "fetched_at",
    "sha256",
    "geometry_status",
    "positional_accuracy_m",
)


@router.get("/config")
def map_config():
    return {
        "api_version": "v1",
        "demo_mode": os.getenv("DATA_MODE", "open_meteo").strip().lower() == "demo",
        "disclaimer": DISCLAIMER,
        "evidence_classes": list(EVIDENCE_CLASSES),
        "supported_horizons": list(HORIZONS),
        "resorts": ["formigal", "panticosa"],
        "base_map": {
            "format": "pmtiles",
            "status": "unavailable",
            "url": None,
            "style": None,
            "bbox": None,
            "attribution": "© OpenStreetMap contributors",
            "license": "ODbL-1.0",
            "reason": "pmtiles_bbox_dataset_not_available",
        },
    }


@router.get("/pistes")
def map_pistes(resort: Literal["formigal", "panticosa"] | None = Query(default=None)):
    return {
        "type": "FeatureCollection",
        "features": [],
        "meta": {
            "status": "no_geometry",
            "reason": "no_approved_public_geometry_dataset",
            "resort": resort,
            "required_feature_properties": list(FEATURE_PROVENANCE_FIELDS),
            "disclaimer": DISCLAIMER,
        },
    }


@router.get("/sectors")
def map_sectors(horizon: Literal["24h", "48h", "72h", "7d", "14d"] = Query(...)):
    return {
        "type": "FeatureCollection",
        "features": [],
        "meta": {
            "status": "no_data",
            "reason": "no_published_sector_timeseries_dataset",
            "horizon": horizon,
            "evidence_class": "MODELADO",
            "disclaimer": DISCLAIMER,
        },
    }
