"""Parse public MAPA/ERHIN basin-scale ASTER snow-resource historical reports."""
from __future__ import annotations

import asyncio
import copy
import hashlib
import re
import time
import unicodedata
from datetime import datetime, timezone
from io import BytesIO
from urllib.parse import urlparse

import httpx
from pypdf import PdfReader

from .mapa_nieve_archive import ROBOTS_URL, USER_AGENT, _robots_allowed, discover_mapa_nieve_archive

TIMEOUT = httpx.Timeout(20.0, connect=6.0)
MAX_PDF_BYTES = 12 * 1024 * 1024
MAX_REPORTS = 50
_cache: dict[str, tuple[float, dict]] = {}
_lock = asyncio.Lock()


def _normalise(text: str) -> str:
    text = text.replace("²", "2").replace("³", "3")
    text = unicodedata.normalize("NFD", text.casefold())
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    return re.sub(r"\s+", " ", text).strip()


def _number(raw: str | None) -> float | None:
    if raw is None:
        return None
    value = raw.strip()
    if not value or value.casefold() in {"nd", "n/d", "-", "—"}:
        return None
    if "," in value:
        value = value.replace(".", "").replace(",", ".")
    elif value.count(".") == 1 and len(value.rsplit(".", 1)[1]) == 3:
        value = value.replace(".", "")
    try:
        return float(value)
    except ValueError:
        return None


def _field(block: str, pattern: str) -> str | None:
    match = re.search(pattern, block)
    return match.group(1).strip() if match else None


def parse_aster_basin_report_text(text: str) -> list[dict]:
    normalized = _normalise(text)
    blocks = re.findall(r"cuenca\s*:\s*(.+?)(?=cuenca\s*:|$)", normalized)
    results = []
    for block in blocks:
        basin = _field(block, r"^(.+?)\s+codigo\s*:")
        if not basin:
            continue
        code = _field(block, r"codigo\s*:\s*([a-z0-9./-]+)")
        area = _number(_field(block, r"superficie\s*\(km2\)\s*:\s*([\d.,]+)"))
        mean_elevation = _number(_field(block, r"cota media\s*\(m\)\s*:\s*([\d.,]+)"))
        snowline = _number(_field(block, r"cota inicio nieve\s*\(m\)\s*:\s*([\d.,]+)"))
        report_date_raw = _field(block, r"fecha\s*:\s*(\d{2}/\d{2}/\d{4})")
        report_date = None
        if report_date_raw:
            try:
                report_date = datetime.strptime(report_date_raw, "%d/%m/%Y").date().isoformat()
            except ValueError:
                pass
        vafn = _number(_field(block, r"vafn\s*\(hm3\)\s*:\s*(nd|[\d.,]+)"))
        snow_area = _number(_field(block, r"superficie innivada\s*\(km2\)\s*:\s*([\d.,]+)"))
        snow_percent = _number(_field(block, r"% superficie innivada\s*:\s*([\d.,]+)"))
        density = _number(_field(block, r"densidad relativa media\s*\(%\)\s*:\s*(nd|[\d.,]+)"))
        if area is None and snow_area is None:
            continue
        results.append({
            "basin": basin,
            "basin_code": code,
            "report_date": report_date,
            "basin_area_km2": area,
            "mean_elevation_m": mean_elevation,
            "snowline_elevation_m": snowline,
            "vafn_hm3": vafn,
            "snow_covered_area_km2": snow_area,
            "snow_covered_percent": snow_percent,
            "mean_density_reported": density,
            "mean_density_source_label": "Densidad relativa media (%)",
            "support": "ASTER_MODEL_FIELD_MEASUREMENTS_SATELLITE",
            "measurement_scale": "BASIN",
        })
    return results


def parse_aster_basin_report_pdf(pdf_bytes: bytes) -> dict:
    if not pdf_bytes or len(pdf_bytes) > MAX_PDF_BYTES or not pdf_bytes.startswith(b"%PDF"):
        raise ValueError("invalid_or_oversized_erhin_pdf")
    reader = PdfReader(BytesIO(pdf_bytes), strict=True)
    text = "\n".join(page.extract_text(extraction_mode="layout") or page.extract_text() or "" for page in reader.pages)
    if not text.strip():
        raise ValueError("erhin_pdf_has_no_extractable_text_ocr_not_attempted")
    basins = parse_aster_basin_report_text(text)
    return {
        "status": "PARSED" if basins else "REVIEW_REQUIRED",
        "pdf_page_count": len(reader.pages),
        "pdf_sha256": hashlib.sha256(pdf_bytes).hexdigest(),
        "basin_summaries": basins,
        "method": "ASTER hydrological model, field measurements and satellite imagery as stated in source report",
        "notice": "VAFN and snow-covered area are basin-scale model outputs, not direct piste measurements or station snow depth.",
    }


async def fetch_erhin_basin_historical_series(*, max_reports: int = 50, force_refresh: bool = False) -> dict:
    if not isinstance(max_reports, int) or max_reports < 1 or max_reports > MAX_REPORTS:
        raise ValueError("max_reports must be between 1 and 50")
    cache_key = str(max_reports)
    now = time.monotonic()
    cached = _cache.get(cache_key)
    if not force_refresh and cached and now < cached[0]:
        result = copy.deepcopy(cached[1])
        result["served_from_cache"] = True
        return result
    async with _lock:
        now = time.monotonic()
        cached = _cache.get(cache_key)
        if not force_refresh and cached and now < cached[0]:
            result = copy.deepcopy(cached[1])
            result["served_from_cache"] = True
            return result
        archive = await discover_mapa_nieve_archive(max_pages=60, resolve_pdf=True)
        if archive.get("status") in {"ROBOTS_UNVERIFIED", "ROBOTS_DISALLOW", "UNAVAILABLE"}:
            return {"status": archive["status"], "source_id":"MAPA_ERHIN_BASIN_HISTORICALS",
                    "reports": [], "notice": archive.get("notice")}
        historical_articles = [item for item in archive.get("articles", [])
                                if item.get("report_type") in {"REMOTE_SENSING", "FIELD_MEASUREMENTS"}]
        candidates = [item for item in historical_articles if item.get("pdf_url")][:max_reports]
        if not candidates:
            return {"status":"UNAVAILABLE","source_id":"MAPA_ERHIN_BASIN_HISTORICALS",
                    "reports":[],"historical_reports_found":len(historical_articles),
                    "notice":"No Ebro remote-sensing PDFs were resolved from the public bibliography."}
        semaphore = asyncio.Semaphore(2)
        async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True,
                                     headers={"User-Agent": USER_AGENT}) as client:
            try:
                robots_response = await client.get(ROBOTS_URL)
                robots_response.raise_for_status()
                robots_text = robots_response.text
            except httpx.HTTPError:
                return {"status":"ROBOTS_UNVERIFIED","source_id":"MAPA_ERHIN_BASIN_HISTORICALS",
                        "reports":[],"notice":"robots.txt could not be revalidated; PDFs were not fetched."}

            async def process(article: dict) -> dict:
                url = article["pdf_url"]
                parsed = urlparse(url)
                if parsed.scheme != "https" or parsed.netloc.casefold() not in {"www.mapa.gob.es","mapa.gob.es"}:
                    return {"article":article,"status":"REJECTED_URL","basin_summaries":[]}
                if not _robots_allowed(robots_text, url):
                    return {"article":article,"status":"ROBOTS_DISALLOW","basin_summaries":[]}
                async with semaphore:
                    try:
                        response = await client.get(url)
                        response.raise_for_status()
                        parsed_pdf = parse_aster_basin_report_pdf(response.content)
                        return {
                            "article_id":article["article_id"],"title":article["title"],
                            "report_date_index":article.get("report_date"),"report_type":article.get("report_type"),"pdf_url":url,
                            **parsed_pdf,
                        }
                    except Exception as exc:
                        return {"article_id":article["article_id"],"title":article["title"],
                                "report_date_index":article.get("report_date"),"report_type":article.get("report_type"),"pdf_url":url,
                                "status":"UNPARSED","basin_summaries":[],"error_code":type(exc).__name__}

            reports = await asyncio.gather(*(process(article) for article in candidates))
        parsed_count = sum(1 for report in reports if report.get("status") == "PARSED")
        status = "AVAILABLE" if (
            parsed_count == len(reports)
            and len(candidates) == len(historical_articles)
            and archive.get("status") == "COMPLETE_CATALOG_SCAN"
        ) else "PARTIAL"
        result = {
            "status": status,
            "source_id": "MAPA_ERHIN_BASIN_HISTORICALS",
            "source_owner": "Ministerio de Agricultura, Pesca y Alimentación / Programa ERHIN",
            "archive_status": archive.get("status"),
            "archive_pages_scanned": archive.get("pages_scanned"),
            "archive_page_errors": archive.get("page_errors", []),
            "archive_articles_found": archive.get("articles_found"),
            "historical_reports_found": len(historical_articles),
            "reports_processed": len(reports),
            "reports_parsed": parsed_count,
            "reports": reports,
            "license_status": "PUBLIC_ACCESS_CONFIRMED_REUSE_RIGHTS_TO_VALIDATE_PER_DOCUMENT",
            "commercial_use_permitted": False,
            "notice": "Basin-scale ASTER outputs only. PDF reports are not stored. Document-level rights remain unverified; no values are attributed to individual pistes.",
            "served_from_cache": False,
        }
        if reports:
            _cache[cache_key] = (time.monotonic() + 86400, copy.deepcopy(result))
        return result
