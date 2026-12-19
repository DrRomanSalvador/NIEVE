"""Parser and read-only fetcher for one publicly indexed Aramón historic snow report.

The PDF is publicly reachable but labelled internal by Aramón; commercial reuse
rights are not established. The parser preserves sector-level support only.
"""
from __future__ import annotations

import asyncio
import copy
import re
import time
import unicodedata
from datetime import datetime, timezone
from io import BytesIO
from zoneinfo import ZoneInfo

import httpx
from pypdf import PdfReader

PUBLIC_REPORT_URL = "https://partesnieve.aramon.com/Ficheros/ARAMON-FORMIGAL/Historico/23108/20151226071450527.pdf"
TIMEOUT = httpx.Timeout(15.0, connect=5.0)
MAX_PDF_BYTES = 8 * 1024 * 1024
CACHE_TTL_SECONDS = 86400
MADRID = ZoneInfo("Europe/Madrid")
SECTORS = ["Sabocos", "Petrosos", "Sextas-Tres Hombres", "Izas-Sarrios", "Anayet", "Portalet"]
MONTHS = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5,
    "junio": 6, "julio": 7, "agosto": 8, "septiembre": 9,
    "octubre": 10, "noviembre": 11, "diciembre": 12,
}
_cache: dict[str, tuple[float, dict]] = {}
_lock = asyncio.Lock()


def _normalise(text: str) -> str:
    value = unicodedata.normalize("NFD", text.casefold())
    value = "".join(ch for ch in value if unicodedata.category(ch) != "Mn")
    return re.sub(r"\s+", " ", value).strip()


def _parse_operator_statuses(text: str, *, start_marker: str, end_marker: str, item_type: str) -> list[dict]:
    lines = text.splitlines()
    start = next((i for i, line in enumerate(lines) if start_marker in _normalise(line)), None)
    if start is None:
        return []
    end = next((i for i in range(start + 1, len(lines)) if end_marker in _normalise(lines[i])), len(lines))
    result = []
    status_pattern = re.compile(r"\b(PA|EP|A|C)\b", re.IGNORECASE)
    for line_number, line in enumerate(lines[start + 1:end], start=start + 2):
        normalized = _normalise(line).upper()
        if not normalized or ("ESTADO" in normalized and (item_type.upper() in normalized or normalized.count("ESTADO") > 1)):
            continue
        cursor = 0
        for match in status_pattern.finditer(normalized):
            name = normalized[cursor:match.start()].strip(" \t|:-")
            cursor = match.end()
            if len(name) < 2 or name in {"REMONT", "PISTA", "PARKING", "ACCESO", "ESTADO"}:
                continue
            code = match.group(1).upper()
            result.append({
                "item_type": item_type,
                "name": name,
                "status_code": code,
                "status": {"A": "OPEN", "C": "CLOSED", "PA": "PARTIALLY_OPEN", "EP": "IN_PROGRESS"}[code],
                "source_line": line_number,
                "source_semantics": "HISTORICAL_OPERATOR_REPORTED_STATUS",
            })
    return result


def _parse_weather_by_elevation(normalized: str) -> list[dict]:
    temperatures = {
        int(elevation): float(value.replace(",", "."))
        for elevation, value in re.findall(
            r"cota\s+(\d{3,4})\s*mts?\.?\s*\(f\)\s*:?\s*(-?\d+(?:[.,]\d+)?)\s*º?c",
            normalized,
        )
    }
    winds = {
        int(elevation): float(value.replace(",", "."))
        for elevation, value in re.findall(
            r"viento\s+(\d{3,4})\s*\(f\)\s*:?\s*(\d+(?:[.,]\d+)?)\s*km/h",
            normalized,
        )
    }
    elevations = sorted(set(temperatures) | set(winds))
    return [
        {
            "elevation_m": elevation,
            "temperature_c": temperatures.get(elevation),
            "wind_speed_kmh": winds.get(elevation),
            "source_semantics": "HISTORICAL_OPERATOR_REPORTED_WEATHER_BY_ELEVATION",
        }
        for elevation in elevations
    ]


def parse_aramon_report_text(text: str, *, retrieved_at: datetime | None = None) -> dict:
    retrieved_at = retrieved_at or datetime.now().astimezone()
    if retrieved_at.tzinfo is None or retrieved_at.utcoffset() is None:
        raise ValueError("retrieved_at must be timezone-aware")
    normalized = _normalise(text)

    date_match = re.search(r"(?:lunes|martes|miercoles|jueves|viernes|sabado|domingo),?\s*(\d{1,2})\s+de\s+([a-z]+)\s+de\s+(\d{4})", normalized)
    time_match = re.search(r"datos informativos a las\s+(\d{1,2}):(\d{2})\s+horas", normalized)
    report_at = None
    if date_match and time_match:
        day, month_name, year = date_match.groups()
        month = MONTHS.get(month_name)
        if month:
            try:
                local = datetime(int(year), month, int(day), int(time_match.group(1)), int(time_match.group(2)), tzinfo=MADRID)
                report_at = local.isoformat()
            except ValueError:
                report_at = None

    header_match = re.search(
        r"sabocos\s+petrosos\s+sextas-tres\s+hombres\s+izas-sarrios\s+anayet\s+portalet\s+espesor en cm\s*:?\s*(.+?)\s+calidad de nieve\s+(.+?)\s+(?=numero de remontes abiertos)",
        normalized,
    )
    sectors = []
    if header_match:
        depth_tokens = re.findall(r"(\d{1,3})\s*-\s*(\d{1,3})", header_match.group(1))
        quality_tokens = header_match.group(2).split()
        if len(depth_tokens) == 6 and len(quality_tokens) == 6:
            for name, depth, quality in zip(SECTORS, depth_tokens, quality_tokens):
                low, high = map(int, depth)
                if low > high:
                    sectors = []
                    break
                sectors.append({
                    "sector": name,
                    "snow_depth_min_cm": low,
                    "snow_depth_max_cm": high,
                    "snow_quality": quality,
                    "measurement_support": "OPERATOR_REPORTED_SECTOR_RANGE",
                })

    lifts_summary = re.search(r"numero de remontes abiertos:\s*(\d+)\s*-\s*capacidad de remontes actual:\s*(\d+)", normalized)
    pistes_summary = re.search(
        r"numero de pistas principales abiertas:\s*(\d+)\s*-\s*km esquiables totales:\s*(\d+(?:[.,]\d+)?)\s*-\s*km esquiables formigal:\s*(\d+(?:[.,]\d+)?)\s*-\s*km esquiables panticosa:\s*(\d+(?:[.,]\d+)?)",
        normalized,
    )
    avalanche = re.search(r"riesgo de aludes:\s*(\d+)\s+([a-z]+)", normalized)
    precipitation = re.search(r"precipitaciones:\s*(si|no)", normalized)
    weather_by_elevation = _parse_weather_by_elevation(normalized)
    lifts = _parse_operator_statuses(
        text, start_marker="numero de remontes abiertos", end_marker="numero de pistas principales abiertas",
        item_type="LIFT",
    )
    pistes = _parse_operator_statuses(
        text, start_marker="numero de pistas principales abiertas", end_marker="parkings",
        item_type="PISTE",
    )
    visibility = re.search(r"visibilidad:\s*([a-z ]+?)(?=\s+(?:riesgo de aludes|precipitaciones|espesor y calidad))", normalized)

    parsed = bool(report_at and len(sectors) == 6)
    return {
        "source_id": "ARAMON_PUBLIC_SNOW_REPORT_ARCHIVE",
        "source_owner": "Aramón",
        "source_url": PUBLIC_REPORT_URL,
        "report_id": "ARAMON_FORMIGAL_20151226_0713",
        "report_at_local": report_at,
        "retrieved_at": retrieved_at.astimezone(timezone.utc).isoformat(),
        "status": "PARSED" if parsed else "REVIEW_REQUIRED",
        "license_status": "PUBLIC_ACCESS_CONFIRMED_REUSE_RIGHTS_NOT_ESTABLISHED",
        "commercial_use_permitted": False,
        "sectors": sectors,
        "weather_by_elevation": weather_by_elevation,
        "visibility_reported": visibility.group(1).strip() if visibility else None,
        "lifts": lifts,
        "pistes": pistes,
        "operational_summary": {
            "open_lifts": int(lifts_summary.group(1)) if lifts_summary else None,
            "lift_capacity": int(lifts_summary.group(2)) if lifts_summary else None,
            "open_main_pistes": int(pistes_summary.group(1)) if pistes_summary else None,
            "skiable_km_total": float(pistes_summary.group(2).replace(",", ".")) if pistes_summary else None,
            "skiable_km_formigal": float(pistes_summary.group(3).replace(",", ".")) if pistes_summary else None,
            "skiable_km_panticosa": float(pistes_summary.group(4).replace(",", ".")) if pistes_summary else None,
            "avalanche_risk_level": int(avalanche.group(1)) if avalanche else None,
            "avalanche_risk_label": avalanche.group(2) if avalanche else None,
            "precipitation_reported": precipitation.group(1) if precipitation else None,
        },
        "measurement_semantics": "dated operator report; sector-level snow depth ranges and reported operational snapshot",
        "limitations": [
            "PDF is labelled internal by Aramón; commercial reuse rights are not established",
            "sector ranges are not individual piste measurements",
            "historical operating status is not current station status",
            "parser requires all six sectors; incomplete extraction is marked REVIEW_REQUIRED",
        ],
    }


def parse_aramon_report_pdf(pdf_bytes: bytes, *, retrieved_at: datetime | None = None) -> dict:
    if not pdf_bytes or len(pdf_bytes) > MAX_PDF_BYTES or not pdf_bytes.startswith(b"%PDF"):
        raise ValueError("invalid_or_oversized_aramon_pdf")
    reader = PdfReader(BytesIO(pdf_bytes), strict=True)
    text = "\n".join((page.extract_text(extraction_mode="layout") or page.extract_text() or "") for page in reader.pages)
    if not text.strip():
        raise ValueError("aramon_pdf_has_no_extractable_text_ocr_not_attempted")
    result = parse_aramon_report_text(text, retrieved_at=retrieved_at)
    result["pdf_page_count"] = len(reader.pages)
    result["pdf_sha256"] = __import__("hashlib").sha256(pdf_bytes).hexdigest()
    return result


async def fetch_aramon_public_historical_report(*, force_refresh: bool = False) -> dict:
    now = time.monotonic()
    cached = _cache.get(PUBLIC_REPORT_URL)
    if not force_refresh and cached and now < cached[0]:
        result = copy.deepcopy(cached[1])
        result["served_from_cache"] = True
        return result
    async with _lock:
        now = time.monotonic()
        cached = _cache.get(PUBLIC_REPORT_URL)
        if not force_refresh and cached and now < cached[0]:
            result = copy.deepcopy(cached[1])
            result["served_from_cache"] = True
            return result
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True,
                                         headers={"User-Agent": "NivoFusion-Pyrenees/0.6.1 (public historical report audit)"}) as client:
                response = await client.get(PUBLIC_REPORT_URL)
                response.raise_for_status()
            result = parse_aramon_report_pdf(response.content)
            result["http_status"] = response.status_code
            result["served_from_cache"] = False
            if result["status"] == "PARSED":
                _cache[PUBLIC_REPORT_URL] = (time.monotonic() + CACHE_TTL_SECONDS, copy.deepcopy(result))
            return result
        except Exception as exc:
            return {
                "source_id": "ARAMON_PUBLIC_HISTORICAL_SNOW_REPORT",
                "source_owner": "Aramón",
                "source_url": PUBLIC_REPORT_URL,
                "status": "UNAVAILABLE",
                "license_status": "PUBLIC_ACCESS_CONFIRMED_REUSE_RIGHTS_NOT_ESTABLISHED",
                "commercial_use_permitted": False,
                "sectors": [],
                "error_code": type(exc).__name__,
                "limitations": ["public PDF could not be fetched or parsed; no fallback values are synthesized"],
            }
