"""AEMET official daily station summaries (rolling seven-day window).

This adapter consumes the public AEMET observation pages, not Open-Meteo.
The daily values are station observations/aggregates, not piste-level conditions.
"""
from __future__ import annotations

import asyncio
import re
from datetime import datetime, timezone
from html.parser import HTMLParser
from typing import Any

import httpx

STATIONS = {
    "formigal": {
        "station_id": "9445L",
        "station_name": "Formigal, Sarrios",
        "elevation_m": 1800,
        "latitude": 42.7625,
        "longitude": -0.3927778,
    },
    "panticosa": {
        "station_id": "9451F",
        "station_name": "Panticosa, Petrosos",
        "elevation_m": 1850,
        "latitude": 42.704444,
        "longitude": -0.2752778,
    },
}
BASE_URL = "https://www.aemet.es/es/eltiempo/observacion/ultimosdatos"
LICENSE_URL = "https://www.aemet.es/es/nota_legal"
ATTRIBUTION = "© AEMET. Autorizado el uso de la información y su reproducción citando a AEMET como autora de la misma."
MONTHS = {
    "ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6,
    "jul": 7, "ago": 8, "sep": 9, "oct": 10, "nov": 11, "dic": 12,
}
DATE_RE = re.compile(r"^\s*(\d{1,2})\s+([a-zñ]+)\.?\s+(\d{4})\s*$", re.I)


class _TableRows(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: list[list[str]] = []
        self._row: list[str] | None = None
        self._cell: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag == "tr":
            self._row = []
        elif tag in {"td", "th"} and self._row is not None:
            self._cell = []
        elif tag == "br" and self._cell is not None:
            self._cell.append(" ")

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in {"td", "th"} and self._row is not None and self._cell is not None:
            self._row.append(" ".join("".join(self._cell).split()))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if self._row:
                self.rows.append(self._row)
            self._row = None
            self._cell = None


def _daily_date(value: str) -> str | None:
    match = DATE_RE.match(value)
    if not match:
        return None
    day, month_name, year = match.groups()
    month = MONTHS.get(month_name.lower()[:3])
    if month is None:
        return None
    try:
        return datetime(int(year), month, int(day)).date().isoformat()
    except ValueError:
        return None


def _number(value: str) -> float | None:
    text = (value or "").strip().replace(",", ".")
    if not text or text in {"-", "—", "–", "NA", "N/D"}:
        return None
    match = re.match(r"^\s*([-+]?\d+(?:\.\d+)?)", text)
    if not match:
        return None
    try:
        return float(match.group(1))
    except ValueError:
        return None


def parse_daily_history_html(html: str, *, limit: int = 7) -> list[dict[str, Any]]:
    """Parse AEMET's daily summary table; missing markers remain None, never zero."""
    parser = _TableRows()
    parser.feed(html)
    records: list[dict[str, Any]] = []
    for row in parser.rows:
        if len(row) < 7:
            continue
        day = _daily_date(row[0])
        if day is None:
            continue
        values = [_number(item) for item in row[1:11]]
        values += [None] * (10 - len(values))
        records.append({
            "date": day,
            "tmax_c": values[0],
            "tmin_c": values[1],
            "tmean_c": values[2],
            "gust_max_kmh": values[3],
            "wind_max_kmh": values[4],
            "precipitation_00_24_mm": values[5],
            "precipitation_00_06_mm": values[6],
            "precipitation_06_12_mm": values[7],
            "precipitation_12_18_mm": values[8],
            "precipitation_18_24_mm": values[9],
            "temporal_resolution": "daily",
        })
    # The AEMET page may return descending dates; keep the most recent seven.
    records.sort(key=lambda item: item["date"], reverse=True)
    return list(reversed(records[:max(1, min(int(limit), 7))]))


async def _fetch_station(client: httpx.AsyncClient, resort: str, station: dict[str, Any]) -> dict[str, Any]:
    url = f"{BASE_URL}?datos=det&k=arn&l={station['station_id']}&w=2"
    response = await client.get(url)
    response.raise_for_status()
    observations = parse_daily_history_html(response.text, limit=7)
    return {
        **station,
        "status": "AVAILABLE" if observations else "NO_DATA",
        "source_url": url,
        "observations": observations,
        "days_returned": len(observations),
        "temporal_resolution": "daily",
        "spatial_scope": "station",
    }


async def fetch_aemet_daily_history() -> dict[str, Any]:
    """Fetch the AEMET rolling daily summaries for Formigal and Panticosa."""
    fetched_at = datetime.now(timezone.utc).isoformat()
    timeout = httpx.Timeout(15.0, connect=5.0)
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        results = await asyncio.gather(
            *(_fetch_station(client, resort, station) for resort, station in STATIONS.items()),
            return_exceptions=True,
        )
    stations: dict[str, Any] = {}
    for resort, result in zip(STATIONS, results):
        if isinstance(result, Exception):
            stations[resort] = {
                **STATIONS[resort],
                "status": "UNAVAILABLE",
                "source_url": f"{BASE_URL}?datos=det&k=arn&l={STATIONS[resort]['station_id']}&w=2",
                "observations": [],
                "days_returned": 0,
                "error_type": type(result).__name__,
                "temporal_resolution": "daily",
            }
        else:
            stations[resort] = result
    available = sum(1 for item in stations.values() if item["status"] == "AVAILABLE")
    status = "ONLINE" if available == len(STATIONS) else ("DEGRADED" if available else "UNAVAILABLE")
    return {
        "status": status,
        "source": "AEMET",
        "fetched_at": fetched_at,
        "days_requested": 7,
        "stations": stations,
        "attribution": ATTRIBUTION,
        "license_reference": LICENSE_URL,
        "limitations": [
            "Daily station summaries; not hourly forecast.",
            "Station observations are not piste-level measurements.",
            "AEMET states that displayed observations are subject to real-time automatic quality control and may contain errors.",
        ],
    }
