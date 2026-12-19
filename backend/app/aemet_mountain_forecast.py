"""AEMET daily mountain forecast for the Aragonese Pyrenees.

The AEMET forecast is a regional daily product, not an hourly or piste-level forecast.
Only text from the official forecast pages is retained. AEMET reuse attribution and
source validity are preserved in the payload.
"""
from __future__ import annotations

import asyncio
import re
import unicodedata
from datetime import datetime, timezone
from html.parser import HTMLParser

import httpx

BASE_URL = "https://www.aemet.es/es/eltiempo/prediccion/montana?p=arn1&w={page}"
SOURCE_ID = "AEMET_MOUNTAIN_DAILY_FORECAST"
PAGES = tuple(range(3, 8))
TIMEOUT = httpx.Timeout(12.0, connect=5.0)
MAX_TEXT = 20_000
SECTION_LABELS = (
    "Estado del cielo",
    "Precipitaciones",
    "Tormentas",
    "Temperaturas",
    "Viento",
)


class _VisibleText(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag.lower() in {"script", "style", "noscript"}:
            self.skip += 1

    def handle_endtag(self, tag):
        if tag.lower() in {"script", "style", "noscript"} and self.skip:
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip and data and data.strip():
            self.parts.append(data.strip())

    def text(self) -> str:
        return re.sub(r"\s+", " ", " ".join(self.parts)).strip()


def _normalise(value: str) -> str:
    decomposed = unicodedata.normalize("NFD", value.casefold())
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


def parse_aemet_mountain_forecast(html: str, *, page: int, fetched_at: datetime | None = None) -> dict:
    if page not in PAGES:
        raise ValueError("aemet_mountain_forecast_page_out_of_range")
    fetched_at = fetched_at or datetime.now(timezone.utc)
    if fetched_at.tzinfo is None or fetched_at.utcoffset() is None:
        raise ValueError("fetched_at_must_be_timezone_aware")
    parser = _VisibleText()
    parser.feed(html)
    visible = parser.text()
    normalized = _normalise(visible)
    validity_match = re.search(r"validez\s*:\s*(.+?)(?=estado del cielo\s*:)", normalized)
    if not validity_match:
        return {
            "status": "UNPARSEABLE",
            "source_id": SOURCE_ID,
            "source_url": BASE_URL.format(page=page),
            "page": page,
            "fetched_at": fetched_at.astimezone(timezone.utc).isoformat(),
            "validity": None,
            "sections": {},
            "summary": None,
        }
    validity = validity_match.group(1).strip()
    positions = []
    for label in SECTION_LABELS:
        match = re.search(re.escape(_normalise(label)) + r"\s*:", normalized)
        if match:
            positions.append((match.start(), match.end(), label))
    positions.sort()
    sections = {}
    for index, (start, content_start, label) in enumerate(positions):
        end = positions[index + 1][0] if index + 1 < len(positions) else len(normalized)
        value = normalized[content_start:end].strip()
        # Exclude navigation/footer text if the source layout changes.
        value = re.split(r"seleccione una zona montanosa|avisos:", value, maxsplit=1)[0].strip()
        if value:
            sections[label.lower().replace(" ", "_")] = value[:3000]
    if not sections:
        return {
            "status": "UNPARSEABLE",
            "source_id": SOURCE_ID,
            "source_url": BASE_URL.format(page=page),
            "page": page,
            "fetched_at": fetched_at.astimezone(timezone.utc).isoformat(),
            "validity": validity,
            "sections": {},
            "summary": None,
        }
    return {
        "status": "AVAILABLE",
        "source_id": SOURCE_ID,
        "source_owner": "Agencia Estatal de Meteorología",
        "source_url": BASE_URL.format(page=page),
        "page": page,
        "fetched_at": fetched_at.astimezone(timezone.utc).isoformat(),
        "validity": validity,
        "forecast_support": "REGIONAL_ARAGONESE_PYRENEES_DAILY",
        "sections": sections,
        "summary": " | ".join(f"{key}: {value}" for key, value in sections.items())[:MAX_TEXT],
        "attribution": "Fuente: AEMET. Información elaborada utilizando datos y predicciones de la Agencia Estatal de Meteorología.",
        "license_reference": "https://www.aemet.es/es/nota_legal",
        "limitations": [
            "regional mountain forecast; not a resort-piste forecast",
            "daily narrative; not hourly data",
            "no numeric snow probability is inferred",
            "snowline text is not measured snow depth",
            "not an official piste opening or safety decision",
        ],
    }


async def fetch_aemet_mountain_forecast(*, pages: tuple[int, ...] = PAGES) -> dict:
    if not pages or any(page not in PAGES for page in pages):
        raise ValueError("aemet_mountain_forecast_pages_invalid")
    fetched_at = datetime.now(timezone.utc)
    headers = {"User-Agent": "NivoFusion-Pyrenees/1.0 (AEMET public forecast; source attribution enabled)"}

    async def fetch_one(client: httpx.AsyncClient, page: int) -> dict:
        url = BASE_URL.format(page=page)
        response = await client.get(url)
        response.raise_for_status()
        return parse_aemet_mountain_forecast(response.text, page=page, fetched_at=fetched_at)

    try:
        async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True, headers=headers) as client:
            results = await asyncio.gather(
                *(fetch_one(client, page) for page in pages),
                return_exceptions=True,
            )
    except httpx.HTTPError as exc:
        return {
            "status": "UNAVAILABLE",
            "source_id": SOURCE_ID,
            "source_url": BASE_URL.format(page=3),
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "days": [],
            "error_type": type(exc).__name__,
        }

    days = []
    errors = []
    for page, result in zip(pages, results):
        if isinstance(result, Exception):
            errors.append({"page": page, "error_type": type(result).__name__})
        elif result.get("status") == "AVAILABLE":
            days.append(result)
        else:
            errors.append({"page": page, "error_type": "UNPARSEABLE"})
    status = "ONLINE" if len(days) == len(pages) else ("DEGRADED" if days else "UNAVAILABLE")
    return {
        "status": status,
        "source_id": SOURCE_ID,
        "source_owner": "Agencia Estatal de Meteorología",
        "source_url": BASE_URL.format(page=3),
        "fetched_at": fetched_at.isoformat(),
        "pages_requested": list(pages),
        "days_returned": len(days),
        "days": days,
        "errors": errors,
        "attribution": "Fuente: AEMET. Información elaborada utilizando datos y predicciones de la Agencia Estatal de Meteorología.",
        "license_reference": "https://www.aemet.es/es/nota_legal",
        "limitations": [
            "regional mountain forecast; not resort-piste forecast",
            "daily narrative; not hourly",
            "no numeric probability is inferred",
            "a missing forecast day remains unavailable",
        ],
    }
