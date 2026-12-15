"""Parse selected numeric historical tables from the public ERHIN 1984-2008 compendium."""
from __future__ import annotations

import asyncio
import copy
import hashlib
import re
import time
import unicodedata
from datetime import datetime
from io import BytesIO
from urllib.robotparser import RobotFileParser

import httpx
from pypdf import PdfReader

BOOK_URL = "https://www.miteco.gob.es/content/dam/miteco/es/agua/temas/evaluacion-de-los-recursos-hidricos/Libro%20ERHIN_tcm30-215000.pdf"
ROBOTS_URL = "https://www.miteco.gob.es/robots.txt"
USER_AGENT = "NivoFusion-Pyrenees/0.6.1 (public MITECO ERHIN compendium)"
TIMEOUT = httpx.Timeout(25.0, connect=6.0)
MAX_BOOK_BYTES = 45 * 1024 * 1024
MAX_BOOK_PAGES = 260
CACHE_TTL = 86400
_cache: tuple[float, dict] | None = None
_lock = asyncio.Lock()

_NUMBER = r"(?:ND|[\d,]+(?:\.\d+)?)"
_CAMPAIGN_ROW = re.compile(
    rf"^\s*(?:(\d{{1,2}})\s+)?(.+?)\s+({_NUMBER})\s+({_NUMBER})\s+({_NUMBER})\s+({_NUMBER})\s+({_NUMBER})\s*$",
    re.IGNORECASE,
)
_CATALOGUE_ROW = re.compile(
    r"^\s*(\d{1,2})\s+(.+?)\s+([A-Z]\d{3}[A-Z]?)\s+(.+?)\s+([\d.,]+)\s+([\d.,]+)\s*$",
    re.IGNORECASE,
)


def _normalise(value: str) -> str:
    value = unicodedata.normalize("NFD", value.casefold())
    return "".join(ch for ch in value if unicodedata.category(ch) != "Mn")


def _number_en(value: str | None) -> float | None:
    if value is None or value.strip().casefold() in {"nd", "n/d", "-"}:
        return None
    raw = value.strip().replace(",", "")
    try:
        return float(raw)
    except ValueError:
        return None


def _number_es(value: str | None) -> float | None:
    if value is None:
        return None
    raw = value.strip()
    if not raw or raw.casefold() in {"nd", "n/d", "-"}:
        return None
    if "," in raw:
        raw = raw.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(?:\.\d{3})+", raw):
        raw = raw.replace(".", "")
    try:
        return float(raw)
    except ValueError:
        return None


def parse_erhin_basin_catalogue(text: str) -> list[dict]:
    start = re.search(r"Cuencas modelizadas con ASTER en el Pirineo", text, re.IGNORECASE)
    if start:
        end = re.search(r"Finalmente, los modelos hidrológicos", text[start.end():], re.IGNORECASE)
        text = text[start.start() : start.end() + end.start()] if end else text[start.start() :]
    rows = []
    for line in text.splitlines():
        match = _CATALOGUE_ROW.match(line.strip())
        if not match:
            continue
        number, basin, station_code, closure_station, area, mean_elevation = match.groups()
        rows.append({
            "basin_number": int(number),
            "river_or_basin": basin.strip(),
            "closure_station_code": station_code,
            "closure_station": closure_station.strip(),
            "basin_area_km2": _number_es(area),
            "mean_elevation_m": _number_es(mean_elevation),
            "measurement_scale": "BASIN",
            "source_printed_page": 55,
        })
    return rows


def parse_erhin_2007_campaign_table(text: str) -> list[dict]:
    date_match = re.search(r"fecha\s*:\s*(23/04/2007)", text, re.IGNORECASE)
    if not date_match:
        return []
    try:
        report_date = datetime.strptime(date_match.group(1), "%d/%m/%Y").date().isoformat()
    except ValueError:
        return []
    start = date_match.start()
    end_match = re.search(r"nd\.\s*=\s*dato no disponible", text[start:], re.IGNORECASE)
    block = text[start : start + end_match.start()] if end_match else text[start:]
    rows = []
    for line in block.splitlines():
        match = _CAMPAIGN_ROW.match(line.strip())
        if not match:
            continue
        number, basin, area, snow_area, snow_percent, relative_density, vafn = match.groups()
        rows.append({
            "basin_number": int(number) if number else None,
            "basin": basin.strip(),
            "report_date": report_date,
            "basin_area_km2": _number_en(area),
            "snow_covered_area_km2": _number_en(snow_area),
            "snow_covered_percent": _number_en(snow_percent),
            "relative_density_mean_reported": _number_en(relative_density),
            "relative_density_source_label": "Densidad relativa media (%)",
            "vafn_hm3": _number_en(vafn),
            "support": "ASTER_MODEL_SATELLITE_AND_FIELD_MEASUREMENTS",
            "measurement_scale": "BASIN",
            "source_printed_page": 58,
        })
    return rows


def parse_miteco_erhin_book_pdf(pdf_bytes: bytes) -> dict:
    if not pdf_bytes or len(pdf_bytes) > MAX_BOOK_BYTES or not pdf_bytes.startswith(b"%PDF"):
        raise ValueError("invalid_or_oversized_erhin_book_pdf")
    reader = PdfReader(BytesIO(pdf_bytes), strict=True)
    if len(reader.pages) > MAX_BOOK_PAGES:
        raise ValueError("erhin_book_page_limit_exceeded")
    pages = []
    for page in reader.pages:
        try:
            pages.append(page.extract_text(extraction_mode="layout") or page.extract_text() or "")
        except Exception:
            pages.append("")
    full_text = "\n".join(pages)
    basin_catalogue = parse_erhin_basin_catalogue(full_text)
    campaign_rows = parse_erhin_2007_campaign_table(full_text)
    status = "PARSED" if len(basin_catalogue) >= 8 and len(campaign_rows) >= 12 else "REVIEW_REQUIRED"
    return {
        "status": status,
        "source_id": "MITECO_ERHIN_BOOK_1984_2008",
        "source_url": BOOK_URL,
        "source_owner": "MITECO / Programa ERHIN",
        "pdf_sha256": hashlib.sha256(pdf_bytes).hexdigest(),
        "pdf_page_count": len(reader.pages),
        "report_date": "2007-04-23",
        "basin_catalogue": basin_catalogue,
        "historical_campaigns": campaign_rows,
        "historical_graph_references": [
            {"printed_page": 59, "period": "1950/51-2005/06", "metric": "Annual precipitation in the ASTER Pyrenees area", "numeric_values_digitized": False},
            {"printed_page": 60, "period": "1950/51-2005/06", "metric": "Annual mean temperature in the ASTER Pyrenees area", "numeric_values_digitized": False},
            {"printed_page": 63, "period": "1950/51-2005/06", "metric": "Historical snow precipitation and maximum snow-water volume", "numeric_values_digitized": False},
            {"printed_page": 68, "period": "2002/03-2006/07", "metric": "ASTER VAFN evolution for Ebro Pyrenees basins", "numeric_values_digitized": False},
            {"printed_page": 74, "period": "2007/08", "metric": "Pyrenees snow-water reserves", "numeric_values_digitized": False},
        ],
        "license_status": "PUBLIC_ACCESS_CONFIRMED_DOCUMENT_REUSE_TERMS_TO_VALIDATE",
        "commercial_use_permitted": False,
        "notice": (
            "The 23/04/2007 values are basin-scale ASTER model outputs combined with satellite imagery "
            "and field measurements, not direct piste measurements. ND remains null; zero remains zero. "
            "Other historical graphs are indexed but not digitized."
        ),
    }


async def fetch_miteco_erhin_book_historicals(*, force_refresh: bool = False) -> dict:
    global _cache
    now = time.monotonic()
    if not force_refresh and _cache and now < _cache[0]:
        result = copy.deepcopy(_cache[1])
        result["served_from_cache"] = True
        return result
    async with _lock:
        now = time.monotonic()
        if not force_refresh and _cache and now < _cache[0]:
            result = copy.deepcopy(_cache[1])
            result["served_from_cache"] = True
            return result
        async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True,
                                     headers={"User-Agent": USER_AGENT}) as client:
            try:
                robots_response = await client.get(ROBOTS_URL)
                robots_response.raise_for_status()
                robots = RobotFileParser()
                robots.parse(robots_response.text.splitlines())
                if not robots.can_fetch(USER_AGENT, BOOK_URL):
                    return {"status": "ROBOTS_DISALLOW", "source_id": "MITECO_ERHIN_BOOK_1984_2008",
                            "notice": "robots.txt disallows the public ERHIN book PDF; no PDF was fetched."}
            except httpx.HTTPError:
                return {"status": "ROBOTS_UNVERIFIED", "source_id": "MITECO_ERHIN_BOOK_1984_2008",
                        "notice": "MITECO robots.txt could not be verified; no PDF was fetched."}
            try:
                response = await client.get(BOOK_URL)
                response.raise_for_status()
                if len(response.content) > MAX_BOOK_BYTES:
                    raise ValueError("erhin_book_download_oversized")
                result = parse_miteco_erhin_book_pdf(response.content)
            except Exception as exc:
                return {"status": "UNAVAILABLE", "source_id": "MITECO_ERHIN_BOOK_1984_2008",
                        "error_code": type(exc).__name__,
                        "notice": "The public ERHIN book could not be parsed; no values were imputed."}
        result["served_from_cache"] = False
        if result.get("status") == "PARSED":
            _cache = (time.monotonic() + CACHE_TTL, copy.deepcopy(result))
        return result
