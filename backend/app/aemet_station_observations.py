"""AEMET official hourly observations for Formigal-Sarrios and Panticosa-Petrosos."""
from __future__ import annotations

import asyncio
import csv
import re
import unicodedata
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


def _csv_rows(content: str) -> list[list[str]]:
    lines = [line for line in content.splitlines() if line.strip()]
    for delimiter in (";", ","):
        parsed = list(csv.reader(lines, delimiter=delimiter))
        if any(len(row) >= 8 for row in parsed):
            return parsed
    return []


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
    if resort not in STATIONS:
        raise ValueError("unknown_aemet_station")
    fetched_at = fetched_at or datetime.now(timezone.utc)
    if fetched_at.tzinfo is None or fetched_at.utcoffset() is None:
        raise ValueError("fetched_at_must_be_timezone_aware")
    parser = _Tables()
    parser.feed(html)
    rows = parser.rows or _csv_rows(html)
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
        "coverage": "last_24_hours_as_published_by_AEMET",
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


DAILY_URL = "https://www.aemet.es/es/eltiempo/observacion/ultimosdatos_espana_resumenes-diarios-anteriores.csv?l={station_id}&w=2"


def _normalise_text(value: str) -> str:
    decomposed = unicodedata.normalize("NFD", value.casefold())
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


def _daily_date(value: str, fetched_at: datetime):
    value_norm = _normalise_text(re.sub(r"\s+", " ", value.strip()))
    local_now = fetched_at.astimezone(MADRID)
    month = None
    day = None
    match = re.search(r"\b(\d{1,2})\s+([a-z]{3,})\b", value_norm)
    if match:
        day = int(match.group(1))
        month = MONTHS.get(match.group(2)[:3])
    else:
        weekday_names = {"lun", "lunes", "mar", "martes", "mie", "miercoles", "jue", "jueves", "vie", "viernes", "sab", "sabado", "dom", "domingo"}
    match = re.search(r"\b([a-z]{3,})\s+(\d{1,2})\b", value_norm)
        if match:
            prefix = match.group(1)
            month = local_now.month if prefix in weekday_names else MONTHS.get(prefix[:3])
            day = int(match.group(2))
        else:
            match = re.search(r"\b(\d{1,2})\b", value_norm)
            if match:
                day = int(match.group(1))
                month = local_now.month
                if local_now.day < 7 and day > local_now.day + 1:
                    month = 12 if local_now.month == 1 else local_now.month - 1
    if not day or not month:
        return None
    year = local_now.year
    try:
        candidate = datetime(year, month, day, tzinfo=MADRID).date()
        if candidate > local_now.date():
            if month > local_now.month or (local_now.day < 7 and day > local_now.day + 1):
                candidate = candidate.replace(year=year - 1) if month > local_now.month else candidate
        return candidate.isoformat()
    except ValueError:
        return None


def parse_aemet_daily_summaries(html: str, *, resort: str, fetched_at: datetime | None = None) -> dict:
    if resort not in STATIONS:
        raise ValueError("unknown_aemet_station")
    fetched_at = fetched_at or datetime.now(timezone.utc)
    if fetched_at.tzinfo is None or fetched_at.utcoffset() is None:
        raise ValueError("fetched_at_must_be_timezone_aware")
    parser = _Tables()
    parser.feed(html)
    rows = parser.rows or _csv_rows(html)
    header_index = None
    headers = []
    for index, row in enumerate(rows):
        normalized = [_normalise_text(cell) for cell in row]
        if any("tmax" in cell or "temperatura maxima" in cell for cell in normalized) and any(
            "tmin" in cell or "temperatura minima" in cell for cell in normalized
        ):
            header_index = index
            headers = normalized
            break
    if header_index is None:
        return {
            "status": "NO_VALUES_REPORTED",
            "source_id": "AEMET_DAILY_STATION_SUMMARIES",
            "resort": resort,
            "station_id": STATIONS[resort]["station_id"],
            "source_url": DAILY_URL.format(station_id=STATIONS[resort]["station_id"]),
            "fetched_at": fetched_at.astimezone(timezone.utc).isoformat(),
            "summaries": [],
        }

    def column(*terms):
        return next((i for i, header in enumerate(headers) if any(term in header for term in terms)), None)

    date_col = 0
    tmax_col = column("tmax", "t. max", "t max", "temperatura maxima")
    tmin_col = column("tmin", "t. min", "t min", "temperatura minima")
    tmean_col = column("tmed", "t. med", "t med", "temperatura media")
    gust_col = column("racha")
    wind_col = column("v. max", "v max", "velocidad maxima")
    precip_col = column("pr. 00-24", "pr 00-24", "pr. 00 - 24", "pr 00 - 24", "precipitacion acumulada", "precipitacion 00-24", "precipitacion 00 - 24")
    summaries = []
    for row in rows[header_index + 1:]:
        if len(row) <= date_col:
            continue
        observed_date = _daily_date(row[date_col], fetched_at)
        if not observed_date:
            continue
        def value_at(index):
            return _number(row[index]) if index is not None and index < len(row) else None
        summary = {
            "date": observed_date,
            "tmax_c": value_at(tmax_col),
            "tmin_c": value_at(tmin_col),
            "tmean_c": value_at(tmean_col),
            "gust_kmh": value_at(gust_col),
            "max_wind_kmh": value_at(wind_col),
            "precipitation_00_24_mm": value_at(precip_col),
            "raw_row": row,
        }
        if any(summary[key] is not None for key in (
            "tmax_c", "tmin_c", "tmean_c", "gust_kmh", "max_wind_kmh", "precipitation_00_24_mm"
        )):
            summaries.append(summary)
    summaries.sort(key=lambda item: item["date"])
    return {
        "status": "AVAILABLE" if summaries else "NO_VALUES_REPORTED",
        "source_id": "AEMET_DAILY_STATION_SUMMARIES",
        "source_owner": "Agencia Estatal de Meteorología",
        "resort": resort,
        "station_id": STATIONS[resort]["station_id"],
        "station_name": STATIONS[resort]["station_name"],
        "source_url": DAILY_URL.format(station_id=STATIONS[resort]["station_id"]),
        "license_reference": LICENSE_URL,
        "attribution": "Fuente: AEMET. Información elaborada utilizando datos y predicciones de la Agencia Estatal de Meteorología.",
        "fetched_at": fetched_at.astimezone(timezone.utc).isoformat(),
        "coverage": "last_7_daily_summaries_as_published_by_AEMET",
        "summaries": summaries[-7:],
        "limitations": [
            "daily meteorological summaries; not snow-depth or piste operational history",
            "station point observation, not piste-level",
            "missing days remain unavailable, not zero",
        ],
    }


async def fetch_aemet_station_observations() -> dict:
    fetched_at = datetime.now(timezone.utc)
    headers = {"User-Agent": "NivoFusion-Pyrenees/1.0 (AEMET public station data; attribution enabled)"}

    async def one(client: httpx.AsyncClient, resort: str) -> dict:
        station = STATIONS[resort]
        hourly_response, daily_response = await asyncio.gather(
            client.get(BASE_URL.format(station_id=station["station_id"])),
            client.get(DAILY_URL.format(station_id=station["station_id"])),
            return_exceptions=True,
        )
        try:
            if isinstance(hourly_response, Exception):
                raise hourly_response
            hourly_response.raise_for_status()
            hourly = parse_aemet_station_observations(hourly_response.text, resort=resort, fetched_at=fetched_at)
        except Exception as exc:
            hourly = {"status": "UNAVAILABLE", "observations": [], "latest_observation": None,
                      "error_type": type(exc).__name__}
        try:
            if isinstance(daily_response, Exception):
                raise daily_response
            daily_response.raise_for_status()
            daily = parse_aemet_daily_summaries(daily_response.text, resort=resort, fetched_at=fetched_at)
        except Exception as exc:
            daily = {"status": "UNAVAILABLE", "summaries": [], "error_type": type(exc).__name__}
        hourly_status = hourly.get("status", "UNAVAILABLE")
        daily_status = daily.get("status", "UNAVAILABLE")
        overall = "AVAILABLE" if hourly_status == "AVAILABLE" or daily_status == "AVAILABLE" else "NO_VALUES_REPORTED"
        return {
            **hourly,
            "status": overall,
            "hourly_status": hourly_status,
            "daily_status": daily_status,
            "daily_source_url": daily.get("source_url", DAILY_URL.format(station_id=station["station_id"])),
            "daily_summaries": daily.get("summaries", []),
        }

    try:
        async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True, headers=headers) as client:
            results = await asyncio.gather(
                *(one(client, resort) for resort in STATIONS),
                return_exceptions=True,
            )
    except httpx.HTTPError as exc:
        return {
            "status": "UNAVAILABLE", "source_id": "AEMET_HOURLY_STATION_OBSERVATIONS",
            "fetched_at": fetched_at.isoformat(), "stations": {},
            "error_type": type(exc).__name__,
        }

    stations = {}
    for resort, result in zip(STATIONS, results):
        if isinstance(result, Exception):
            stations[resort] = {"status": "UNAVAILABLE", "error_type": type(result).__name__}
        else:
            stations[resort] = result
    available = sum(item.get("status") == "AVAILABLE" for item in stations.values())
    status = "ONLINE" if available == len(STATIONS) else ("DEGRADED" if available else "UNAVAILABLE")
    return {
        "status": status,
        "source_id": "AEMET_HOURLY_STATION_OBSERVATIONS",
        "source_owner": "Agencia Estatal de Meteorología",
        "fetched_at": fetched_at.isoformat(),
        "stations": stations,
        "attribution": "Fuente: AEMET. Información elaborada utilizando datos y predicciones de la Agencia Estatal de Meteorología.",
        "license_reference": LICENSE_URL,
    }
