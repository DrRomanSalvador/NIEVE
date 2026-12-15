"""Exact national ERHIN VAFN snapshots transcribed from the official PAE 2012 table."""
from __future__ import annotations

SOURCE_URL = (
    "https://www.miteco.gob.es/content/dam/miteco/es/calidad-y-evaluacion-ambiental/"
    "publicaciones/PAE_2012_completo_baja_tcm30-185199.pdf"
)

SNAPSHOTS = [
    {
        "report_date": "2011-06-30",
        "modelled_surface_km2": 48386.9,
        "vafn_hm3": 0.3,
        "contributions_hm3": 24644.2,
        "table_page": 60,
    },
    {
        "report_date": "2012-06-02",
        "modelled_surface_km2": 48386.9,
        "vafn_hm3": 32.8,
        "contributions_hm3": 12629.7,
        "table_page": 60,
    },
    {
        "report_date": "2013-04-07",
        "modelled_surface_km2": 48664.5,
        "vafn_hm3": 2654.3,
        "contributions_hm3": 21281.2,
        "table_page": 60,
    },
]


def get_miteco_erhin_national_vafn_snapshots() -> dict:
    return {
        "status": "AVAILABLE",
        "source_id": "MITECO_ERHIN_NATIONAL_VAFN_SNAPSHOTS_2011_2013",
        "source_url": SOURCE_URL,
        "source_page": 60,
        "source_owner": "MAGRAMA / Programa ERHIN",
        "variable": "Volumen de agua en forma de nieve (VAFN)",
        "vafn_unit": "hm3",
        "surface_unit": "km2",
        "contributions_unit": "hm3",
        "spatial_support": "NATIONAL_TOTAL_FOUR_MOUNTAIN_SYSTEMS",
        "modelled_area_note": (
            "The report states that the national modelled area includes the Pyrenees, "
            "Cantabrian Mountains, Central System and Sierra Nevada. It also reports 72 "
            "modelled basins in the national programme; the 2011–2012 inventory lists "
            "16 basins for the Ebro Hydrographic Confederation."
        ),
        "snapshots": [dict(item) for item in SNAPSHOTS],
        "provenance": "EXACT_VALUES_TRANSCRIBED_FROM_OFFICIAL_TABLE",
        "notice": (
            "These are national-scale ERHIN programme model outputs, not direct snow-depth "
            "measurements and not a Pyrenees-only or piste-level series. Values are transcribed "
            "from a table; no graph digitization or spatial disaggregation has been performed."
        ),
    }
