"""Fail-closed adapter for the public Aramon daily snow report.

Only dated, explicitly labelled sector depth ranges are accepted. Missing, stale,
ambiguous or unscoped values remain unavailable; no value is inferred from webcams,
weather forecasts, search snippets or neighboring sectors.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
import asyncio
import hashlib
import re
import time
import unicodedata
from zoneinfo import ZoneInfo

import httpx

ARAMON_URL = "https://www.aramon.com/formigal-panticosa/partes/parteNieve?prevision=0"
MAX_AGE = timedelta(hours=36)
CACHE_TTL_SECONDS = 600
MADRID = ZoneInfo("Europe/Madrid")

SECTORS = {
    "sextas-tres-hombres": ("formigal", "Tres Hombres–Sextas", ("sextas - tres hombres", "tres hombres - sextas", "tres hombres", "sextas")),
    "izas-sarrios": ("formigal", "Izas–Sarrios", ("izas - sarrios", "izas/sarrios", "izas", "sarrios")),
    "anayet": ("formigal", "Anayet", ("anayet",)),
    "portalet": ("formigal", "Portalet", ("portalet",)),
    "sabocos": ("panticosa", "Sabocos", ("sabocos",)),
    "petrosos": ("panticosa", "Petrosos", ("petrosos",)),
}
MONTHS = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5,
    "junio": 6, "julio": 7, "agosto": 8, "septiembre": 9,
    "octubre": 10, "noviembre": 11, "diciembre": 12,
}


class _VisibleText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self._skip_tags = 0

    def handle_starttag(self, tag, attrs):
        if tag.lower() in {"script", "style", "noscript"}:
            self._skip_tags += 1

    def handle_endtag(self, tag):
        if tag.lower() in {"script", "style", "noscript"} and self._skip_tags:
            self._skip_tags -= 1

    def handle_data(self, data):
        if not self._skip_tags and data and data.strip():
            self.parts.append(data.strip())

    def text(self):
        return re.sub(r"\s+", " ", " ".join(self.parts)).strip()


def _normalise(value: str) -> str:
    decomposed = unicodedata.normalize("NFD", value.lower())
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn").replace("–", "-").replace("—", "-")


def _issued_at(text: str) -> datetime | None:
    normalized = _normalise(text)
    time_match = re.search(r"emitido\s+a\s+las\s+(\d{1,2}):(\d{2})", normalized)
    date_match = re.search(r"del\s+(\d{1,2})\s+de\s+([a-z]+)\s+de\s+(\d{4})", normalized)
    if not time_match or not date_match:
        return None
    hour, minute = time_match.groups()
    day, month_name, year = date_match.groups()
    month = MONTHS.get(month_name)
    if month is None:
        return None
    try:
        return datetime(int(year), month, int(day), int(hour), int(minute), tzinfo=MADRID).astimezone(timezone.utc)
    except ValueError:
        return None

def _sector_for_position(text: str, position: int) -> str | None:
    preceding = text[max(0, position - 700):position]
    candidates = []
    for key, (_, _, aliases) in SECTORS.items():
        for alias in aliases:
            idx = preceding.rfind(alias)
            if idx >= 0:
                candidates.append((idx, key))
    if not candidates:
        return None
    return max(candidates)[1]


def parse_aramon_report(html: str, *, now: datetime | None = None) -> dict:
    """Parse current public HTML; accept only fresh, sector-attributed numeric ranges."""
    parser = _VisibleText()
    parser.feed(html)
    visible = parser.text()
    normalized = _normalise(visible)
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must be timezone-aware")

    issued_at = _issued_at(visible)
    age_hours = None if issued_at is None else round((now.astimezone(timezone.utc) - issued_at).total_seconds() / 3600, 2)
    if issued_at is None:
        freshness = "unusable_missing_issue_timestamp"
    elif issued_at > now.astimezone(timezone.utc) + timedelta(hours=2):
        freshness = "unusable_future_issue_timestamp"
    elif now.astimezone(timezone.utc) - issued_at > MAX_AGE:
        freshness = "stale"
    else:
        freshness = "fresh"

    station_closed = bool(re.search(r"estacion\s+cerrada", normalized))
    observations = {}
    ambiguous_sectors = set()
    if freshness == "fresh":
        # The source label is mandatory. Generic fractions elsewhere in the page
        # (open pistes, lifts, km) are intentionally not interpreted as snow depth.
        pattern = re.compile(r"espesor\s+de\s+la\s+nieve\s*:?\s*(\d{1,3})\s*/\s*(\d{1,3})")
        for match in pattern.finditer(normalized):
            sector_key = _sector_for_position(normalized, match.start())
            if sector_key is None or sector_key in ambiguous_sectors:
                continue
            minimum, maximum = int(match.group(1)), int(match.group(2))
            if minimum < 0 or maximum < minimum or maximum > 1000:
                continue
            resort, sector, _ = SECTORS[sector_key]
            # Multiple conflicting values for one sector make that sector unusable.
            if sector_key in observations:
                observations.pop(sector_key, None)
                ambiguous_sectors.add(sector_key)
                continue
            observations[sector_key] = {
                "resort": resort,
                "sector": sector,
                "depth_min_cm": minimum,
                "depth_max_cm": maximum,
                "unit": "cm",
                "observed_at": issued_at.isoformat(),
                "source_id": "aramon_public_daily_snow_report",
                "source_record_id": f"{issued_at.isoformat()}:{sector_key}",
                "source_url": ARAMON_URL,
                "spatial_scope": "sector_report_not_individual_piste",
                "quality_flag": "unchecked",
            }

    payload_hash = hashlib.sha256(html.encode("utf-8")).hexdigest()
    if freshness != "fresh":
        status = freshness
    elif observations:
        status = "fresh_sector_depth_observations"
    else:
        status = "fresh_report_without_usable_sector_depths"

    return {
        "provider": "aramon",
        "source_url": ARAMON_URL,
        "report_issued_at": None if issued_at is None else issued_at.isoformat(),
        "fetched_at": now.astimezone(timezone.utc).isoformat(),
        "age_hours": age_hours,
        "freshness": freshness,
        "station_closed": station_closed,
        "status": status,
        "observations": observations,
        "payload_sha256": payload_hash,
        "limitations": [
            "station_sector_report_not_piste_measurement",
            "depth_range_not_snow_water_equivalent",
            "no_density_or_internal_snow_temperature_observation",
            "source_page_may_omit_numeric_depths",
        ],
    }


_cache = {"expires": 0.0, "value": None}
_fetch_lock = asyncio.Lock()


async def fetch_aramon_report(*, force_refresh: bool = False, now: datetime | None = None) -> dict:
    """Fetch Aramon with TTL cache and single-flight refresh; errors fail closed."""
    current = time.monotonic()
    if not force_refresh and _cache["value"] is not None and current < _cache["expires"]:
        return _cache["value"]
    async with _fetch_lock:
        current = time.monotonic()
        if not force_refresh and _cache["value"] is not None and current < _cache["expires"]:
            return _cache["value"]
        async with httpx.AsyncClient(
            timeout=20, follow_redirects=True,
            headers={"User-Agent": "NivoFormigal/0.7.0 (public-data research)"},
        ) as client:
            response = await client.get(ARAMON_URL)
            response.raise_for_status()
            parsed = parse_aramon_report(response.text, now=now)
        _cache["value"] = parsed
        _cache["expires"] = time.monotonic() + CACHE_TTL_SECONDS
        return parsed


def sector_observation(report: dict | None, resort: str, sector: str) -> dict | None:
    """Return only an observation explicitly attributed to this resort-sector."""
    if not report or report.get("freshness") != "fresh":
        return None
    for item in report.get("observations", {}).values():
        if item.get("resort") == resort and item.get("sector") == sector:
            return item
    return None
