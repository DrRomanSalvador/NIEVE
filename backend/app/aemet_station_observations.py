"""AEMET official hourly observations for Formigal-Sarrios and Panticosa-Petrosos."""
from __future__ import annotations

import asyncio
import re
from datetime import datetime, timezone
from html.parser import HTMLParser
from zoneinfo import ZoneInfo

import httpx

MADRID = ZoneInfo("Europe/Madrid")
BASE_URL = "https://www.aemet.es/es/eltiempo/observacion/ultimosdatos_3129_datos-horarios.csv?l={station_id}&w=1"
LICENSE_URL = "https://www.aemet.es/es/nota_legal"
TIMEOUT = httpx.Timeout(12.0, connect=5.0)
STATIONS = {
    "formigal": {
        "station_id": "9445L", "station_name": "Formigal, Sarrios",
        "elevation_m": 1800, "latitude": 42.7625, "longitude": -0.3927778,
    },
    "panticosa": {
        "station_id": "9451F", "station_name": "Panticosa, Petrosos",
        "elevation_m": 1850, "latitude": 42.7044444, "longitude": -0.2752778,
    },
}
MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
    "ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6,
    "jul": 7, "ago": 8, "sep": 9, "oct": 10, "nov": 11, "dic": 12,
}


class _Tables(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows: list[list[str]] = []
        self.row: list[str] | None = None
        self.cell: list[str] | None = None
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in {"script", "style", "noscript"}:
            self.skip += 1
        elif not self.skip and tag == "tr":
            self.row = []
        elif not self.skip and tag in {"td", "th"} and self.row is not None:
            self.cell = []

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in {"script", "style", "noscript"} and self.skip:
            self.skip -= 1
        elif not self.skip and tag in {"td", "th"} and self.row is not None and self.cell is not None:
            self.row.append(re.sub(r"\s+", " ", " ".join(self.cell)).strip())
            self.cell = None
        elif not self.skip and tag == "tr" and self.row is not None:
            if self.row:
                self.rows.append(self.row)
            self.row = None
            self.cell = None

    def handle_data(self, data):
        if not self.skip and self.cell is not None and data and data.strip():
            self.cell.append(data.strip())


def _number(value: str) -> float | None:
    value = value.strip().replace(",", ".")
    if not value or value in {"-", "—", "–", "Ip"}:
        return None
    match = re.search(r"-?\d+(?:\.\d+)?", value)
    return float(match.group(0)) if match else None


def _wind(value: str) -> dict:
    value = value.strip()
    if not value or value in {"-", "—", "–"}:
        return {"direction": None, "speed_kmh": None, "raw": value or None}
    match = re.match(r"(.+?)\s+(-?\d+(?:[.,]\d+)?)$", value)
    if not match:
        return {"direction": None, "speed_kmh": _number(value), "raw": value}
    return {
        "direction": match.group(1).strip(),
        "speed_kmh": _number(match.group(2)),
        "raw": value,
    }


def _row_time(value: str, fetched_at: datetime) -> datetime | None:
    value = re.sub(r"\s+", " ", value.strip())
    # AEMET pages return either "Dec 19 09:00" or "19 dic 09:00".
    match = re.match(r"([A-Za-zÁÉÍÓÚáéíóú]{3,})\s+(\d{1,2})\s+(\d{1,2}):(\d{2})$", value)
    if match:
        month_name, day, hour, minute = match.groups()
        month = MONTHS.get(month_name[:3].lower())
    else:
        match = re.match(r"(\d{1,2})\s+([A-Za-zÁÉÍÓÚáéíóú]{3,})\s+(\d{1,2}):(\d{2})$", value)
        if not match:
            return None
        day, month_name, hour, minute = match.groups()
        month = MONTHS.get(month_name[:3].lower())
    if month is None:
        return None
    local_now = fetched_at.astimezone(MADRID)
    year = local_now.year
    try:
        candidate = datetime(year, month, int(day), int(hour), int(minute), tzinfo=MADRID)
        if candidate > local_now.replace(second=0, microsecond=0):
            candidate = candidate.replace(year=year - 1) if month > local_now.month else candidate
        if (local_now - candidate).days > 300:
            candidate = candidate.replace(year=year + 1)
        return candidate.astimezone(timezone.utc)
    except ValueError:
        return None


def parse_aemet_station_observations(html: str, *, resort: str, fetched_at: datetime | None = None) -> dict:
    """Legacy parser for the retired AEMET HTML page; production fetch uses OpenData JSON."""
    if resort not in STATIONS:
        raise ValueError("unknown_aemet_station")
    fetched_at = fetched_at or datetime.now(timezone.utc)
    if fetched_at.tzinfo is None or fetched_at.utcoffset() is None:
        raise ValueError("fetched_at_must_be_timezone_aware")
    parser = _Tables()
    parser.feed(html)
    rows = parser.rows
    observations = []
    for row in rows:
        if len(row) < 8:
            continue
        observed_at = _row_time(row[0], fetched_at)
        if observed_at is None:
            continue
        wind = _wind(row[2])
        gust = _wind(row[3])
        observations.append({
            "observed_at": observed_at.isoformat(),
            "temperature_c": _number(row[1]),
            "wind": wind,
            "gust": gust,
            "precipitation_mm": _number(row[4]),
            "pressure_hpa": _number(row[5]),
            "pressure_trend_hpa": _number(row[6]),
            "relative_humidity_pct": _number(row[7]),
            "raw_row": row[:8],
            "qc": "AEMET_REALTIME_QC_ONLY_ERRORS_NOT_EXCLUDED",
        })
    station = STATIONS[resort]
    observations.sort(key=lambda item: item["observed_at"])
    return {
        "status": "AVAILABLE" if observations else "NO_VALUES_REPORTED",
        "source_id": "AEMET_HOURLY_STATION_OBSERVATIONS",
        "source_owner": "Agencia Estatal de Meteorología",
        "resort": resort,
        **station,
        "source_url": BASE_URL.format(station_id=station["station_id"]),
        "license_reference": LICENSE_URL,
        "attribution": "Fuente: AEMET. Información elaborada utilizando datos y predicciones de la Agencia Estatal de Meteorología.",
        "fetched_at": fetched_at.astimezone(timezone.utc).isoformat(),
        "coverage": "legacy_html_page_coverage_not_used_by_production_fetch",
        "nominal_frequency": "hourly; actual station transmission may be delayed",
        "observations": observations,
        "latest_observation": observations[-1] if observations else None,
        "limitations": [
            "point observation at the named station, not piste-level",
            "AEMET reports real-time quality checks only; errors may remain",
            "missing rows are unavailable, not zero",
            "not a snow-depth sensor or piste opening status",
        ],
    }


async def fetch_aemet_station_observations() -> dict:
    """Fetch official AEMET OpenData hourly observations for verified station IDs."""
    from .aemet_open_data import fetch_aemet_hourly_observations

    fetched_at = datetime.now(timezone.utc)

    async def one(resort: str, station: dict) -> dict:
        result = await fetch_aemet_hourly_observations(station["station_id"])
        return {
            **station,
            **result,
            "resort": resort,
            "source_id": "AEMET_HOURLY_STATION_OBSERVATIONS",
            "source_owner": "Agencia Estatal de Meteorología",
            "measurement_support": "AEMET_OFFICIAL_HOURLY_STATION_POINT",
            "license_reference": LICENSE_URL,
            "attribution": "Fuente: AEMET. Información elaborada utilizando datos y predicciones de la Agencia Estatal de Meteorología.",
            "limitations": [
                "rolling last-12-hour hourly station observations, not a forecast",
                "point observation at the named station, not piste-level",
                "missing rows are unavailable, not zero",
                "solid precipitation is not snow depth or snow water equivalent",
            ],
        }

    results = await asyncio.gather(
        *(one(resort, station) for resort, station in STATIONS.items()),
        return_exceptions=True,
    )
    stations = {}
    for resort, result in zip(STATIONS, results):
        if isinstance(result, Exception):
            stations[resort] = {
                **STATIONS[resort],
                "status": "UNAVAILABLE",
                "source_id": "AEMET_HOURLY_STATION_OBSERVATIONS",
                "error_type": type(result).__name__,
            }
        else:
            stations[resort] = result

    statuses = [item.get("status") for item in stations.values()]
    available = sum(status == "AVAILABLE" for status in statuses)
    if available == len(STATIONS):
        status = "ONLINE"
    elif available:
        status = "DEGRADED"
    elif all(value == "LISTA_SIN_CLAVE" for value in statuses):
        status = "LISTA_SIN_CLAVE"
    elif all(value == "NO_VALUES_REPORTED" for value in statuses):
        status = "NO_VALUES_REPORTED"
    else:
        status = "UNAVAILABLE"

    return {
        "status": status,
        "source_id": "AEMET_HOURLY_STATION_OBSERVATIONS",
        "source_owner": "Agencia Estatal de Meteorología",
        "fetched_at": fetched_at.isoformat(),
        "coverage": "AEMET_ROLLING_LAST_12_HOURS",
        "stations": stations,
        "attribution": "Fuente: AEMET. Información elaborada utilizando datos y predicciones de la Agencia Estatal de Meteorología.",
        "license_reference": LICENSE_URL,
    }
