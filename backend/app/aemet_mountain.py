"""Public AEMET mountain bulletin parser for named snow-monitoring stations.

Values are reported at station support only. No spatial interpolation to ski pistes
is performed. Missing station values remain unavailable.
"""
from __future__ import annotations

import asyncio
import copy
import re
import time
import unicodedata
from datetime import datetime, timezone
from html.parser import HTMLParser
from zoneinfo import ZoneInfo

import httpx

AEMET_MOUNTAIN_URL = "https://www.aemet.es/es/eltiempo/prediccion/montana?p=arn1&w=2"
TIMEOUT = httpx.Timeout(8.0, connect=4.0)
CACHE_TTL_SECONDS = 600
MAX_OBSERVATION_AGE_SECONDS = 36 * 60 * 60
FUTURE_TOLERANCE_SECONDS = 5 * 60
MADRID = ZoneInfo("Europe/Madrid")
MONTHS = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5,
    "junio": 6, "julio": 7, "agosto": 8, "septiembre": 9,
    "octubre": 10, "noviembre": 11, "diciembre": 12,
}
STATIONS = {
    "formigal_sarrios": {"name": "Formigal Sarrios", "resort": "formigal", "elevation_m": 1800},
    "panticosa_petrosos": {"name": "Panticosa Petrosos", "resort": "panticosa", "elevation_m": 1850},
}


class _Text(HTMLParser):
    def __init__(self):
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

    def value(self) -> str:
        return re.sub(r"\s+", " ", " ".join(self.parts)).strip()


def _normalise(value: str) -> str:
    value = unicodedata.normalize("NFD", value.casefold())
    return "".join(ch for ch in value if unicodedata.category(ch) != "Mn")


def _bulletin_time(text: str) -> datetime | None:
    normalized = _normalise(text)
    match = re.search(
        r"24\s*horas\s+previas\s+a\s+las\s+(\d{1,2}):00\s+hora\s+oficial\s+del\s+(\d{1,2})\s+de\s+([a-z]+)\s+de\s+(\d{4})",
        normalized,
    )
    if not match:
        return None
    hour, day, month_name, year = match.groups()
    month = MONTHS.get(month_name)
    if month is None:
        return None
    try:
        return datetime(int(year), month, int(day), int(hour), tzinfo=MADRID).astimezone(timezone.utc)
    except ValueError:
        return None


def parse_aemet_mountain_bulletin(html: str, *, fetched_at: datetime | None = None) -> dict:
    parser = _Text()
    parser.feed(html)
    text = parser.value()
    normalized = _normalise(text)
    fetched_at = fetched_at or datetime.now(timezone.utc)
    if fetched_at.tzinfo is None or fetched_at.utcoffset() is None:
        raise ValueError("fetched_at must be timezone-aware")
    bulletin_at = _bulletin_time(text)
    observations = []
    # Only explicit named station measurements from AEMET's mountain bulletin.
    pattern = re.compile(
        r"(\d+(?:[.,]\d+)?)\s*cm\s+en\s+(formigal\s+sarrios|panticosa\s+petrosos)\s*\((\d{3,4})\s*m\)",
        re.IGNORECASE,
    )
    if bulletin_at is not None:
        for match in pattern.finditer(normalized):
            value, station_label, elevation = match.groups()
            key = "formigal_sarrios" if "formigal" in station_label else "panticosa_petrosos"
            station = STATIONS[key]
            if int(elevation) != station["elevation_m"]:
                continue
            observations.append({
                "station_id": key,
                "station_name": station["name"],
                "resort": station["resort"],
                "elevation_m": station["elevation_m"],
                "variable": "snow_depth",
                "value_cm": float(value.replace(",", ".")),
                "value_semantics": "TOTAL_SNOWPACK_DEPTH_AT_NAMED_STATION",
                "valid_at": bulletin_at.isoformat(),
                "measurement_support": "AEMET_NAMED_STATION",
                "source_owner": "AEMET",
                "source_url": AEMET_MOUNTAIN_URL,
                "quality": "SOURCE_REPORTED_NOT_INDEPENDENTLY_FIELD_VERIFIED",
            })
    age_seconds = None if bulletin_at is None else (fetched_at.astimezone(timezone.utc) - bulletin_at).total_seconds()
    if age_seconds is not None and age_seconds < -FUTURE_TOLERANCE_SECONDS:
        observations = []
        status = "INVALID_FUTURE_TIMESTAMP"
    elif observations and age_seconds is not None and age_seconds > MAX_OBSERVATION_AGE_SECONDS:
        status = "STALE"
    else:
        status = "AVAILABLE" if observations else "NO_USABLE_STATION_OBSERVATIONS"
    return {
        "source": "AEMET_MOUNTAIN_BULLETIN",
        "source_url": AEMET_MOUNTAIN_URL,
        "fetched_at": fetched_at.astimezone(timezone.utc).isoformat(),
        "valid_at": None if bulletin_at is None else bulletin_at.isoformat(),
        "observation_age_seconds": None if age_seconds is None else max(0, int(age_seconds)),
        "freshness_limit_seconds": MAX_OBSERVATION_AGE_SECONDS,
        "status": status,
        "observations": observations,
        "measurement_semantics": "AEMET-reported fresh-snow accumulation over the previous 24 hours at named mountain stations; not total snowpack depth and not piste-level",
        "limitations": [
            "the bulletin's total snow depth is distinct from fresh snowfall over a 24-hour period",
            "station point measurements are not representative of every piste",
            "bulletin cadence and station inclusion vary",
            "absence of a station row is unavailable, not zero",
        ],
    }


_cache = {"expires": 0.0, "value": None}
_lock = asyncio.Lock()


async def fetch_aemet_mountain_bulletin(*, force_refresh: bool = False) -> dict:
    now = time.monotonic()
    if not force_refresh and _cache["value"] is not None and now < _cache["expires"]:
        result = copy.deepcopy(_cache["value"])
        result["served_from_cache"] = True
        return result
    async with _lock:
        now = time.monotonic()
        if not force_refresh and _cache["value"] is not None and now < _cache["expires"]:
            result = copy.deepcopy(_cache["value"])
            result["served_from_cache"] = True
            return result
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True,
                                         headers={"User-Agent": "NivoFusion-Pyrenees/0.6.1 (public AEMET data)"}) as client:
                response = await client.get(AEMET_MOUNTAIN_URL)
                response.raise_for_status()
            payload = parse_aemet_mountain_bulletin(response.text)
            payload["http_status"] = response.status_code
            payload["served_from_cache"] = False
            if payload["status"] == "AVAILABLE":
                _cache.update({"expires": time.monotonic() + CACHE_TTL_SECONDS, "value": copy.deepcopy(payload)})
            return payload
        except (httpx.HTTPError, ValueError):
            return {
                "source": "AEMET_MOUNTAIN_BULLETIN",
                "source_url": AEMET_MOUNTAIN_URL,
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "status": "UNAVAILABLE",
                "observations": [],
                "served_from_cache": False,
                "limitations": ["public bulletin fetch or parsing failed; no fallback values are synthesized"],
            }
