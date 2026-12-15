"""Read-only SAIH Ebro telenivometer page ingestion with explicit missingness."""
from __future__ import annotations

import asyncio
import copy
import re
import time
from datetime import datetime, timezone
from html.parser import HTMLParser
from zoneinfo import ZoneInfo
from urllib.parse import urlparse

import httpx

from .saih_snow_stations import load_saih_snow_stations

TIMEOUT = httpx.Timeout(8.0, connect=4.0)
CACHE_TTL_SECONDS = 600
LOCAL_TZ = ZoneInfo("Europe/Madrid")
NUMBER = re.compile(r"(-?\d+(?:[.,]\d+)?)\s*(cm|mm|mbar|º\s*C|°\s*C)?", re.IGNORECASE)
DATE = re.compile(r"(\d{2}/\d{2}/\d{4})\s+(\d{2}:\d{2})")


class _Rows(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows: list[list[str]] = []
        self.tables: list[list[list[str]]] = []
        self.table: list[list[str]] | None = None
        self.row: list[str] | None = None
        self.cell: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag == "table":
            self.table = []
        elif tag == "tr":
            self.row = []
        elif tag in {"td", "th"} and self.row is not None:
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None and data and data.strip():
            self.cell.append(data.strip())

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in {"td", "th"} and self.row is not None and self.cell is not None:
            self.row.append(re.sub(r"\s+", " ", " ".join(self.cell)).strip())
            self.cell = None
        elif tag == "tr" and self.row is not None:
            if self.row:
                self.rows.append(self.row)
                if self.table is not None:
                    self.table.append(self.row)
            self.row = None
            self.cell = None
        elif tag == "table" and self.table is not None:
            if self.table:
                self.tables.append(self.table)
            self.table = None


def _parse_timestamp(value: str) -> tuple[str | None, str | None]:
    match = DATE.search(value)
    if not match:
        return None, None
    try:
        local = datetime.strptime(" ".join(match.groups()), "%d/%m/%Y %H:%M").replace(tzinfo=LOCAL_TZ)
    except ValueError:
        return None, None
    return local.isoformat(), local.astimezone(timezone.utc).isoformat()


def _historical_statistics(parser: _Rows) -> list[dict]:
    variable_rules = (
        ("altura de nieve", "snow_depth", "cm"),
        ("equivalente en agua", "snow_water_equivalent", "mm"),
        ("temperatura ambiente", "air_temperature", "C"),
        ("presion atmosferica", "atmospheric_pressure", "mbar"),
        ("presión atmosférica", "atmospheric_pressure", "mbar"),
    )
    periods = ("CURRENT_MONTH", "PREVIOUS_MONTH", "PREVIOUS_YEAR")
    results = []
    for table_index, table in enumerate(parser.tables[1:4]):
        period = periods[table_index]
        header = next((i for i,row in enumerate(table) if len(row) >= 5
                       and row[0].casefold() == "señal"
                       and "mín" in row[2].casefold()
                       and ("med" in row[3].casefold() or "media" in row[3].casefold())), None)
        if header is None:
            continue
        for row in table[header+1:]:
            if len(row) < 5:
                continue
            label = row[0].casefold()
            matched = next((rule for rule in variable_rules if rule[0] in label), None)
            if not matched:
                continue
            _, variable, unit = matched
            cells = row[1:6]
            values = []
            for cell in cells:
                if not cell.strip() or cell.strip() in {"-", "—", "ND", "N/D"}:
                    values.append(None)
                    continue
                number = NUMBER.search(cell)
                values.append(float(number.group(1).replace(",", ".")) if number else None)
            values += [None] * (5-len(values))
            results.append({
                "period":period,
                "variable":variable,
                "unit":unit,
                "day_1":values[0],
                "minimum":values[1],
                "mean":values[2],
                "maximum":values[3],
                "accumulated":values[4],
                "source_table_index":table_index+1,
                "measurement_support":"SAIH_TELENIVOMETER_HISTORICAL_STATISTIC",
                "status":"SOURCE_REPORTED" if any(value is not None for value in values) else "UNAVAILABLE",
            })
    return results


def parse_saih_telenivometer_page(html: str, station: dict, *, fetched_at: datetime | None = None) -> dict:
    parser = _Rows()
    parser.feed(html)
    fetched_at = fetched_at or datetime.now(timezone.utc)
    if fetched_at.tzinfo is None or fetched_at.utcoffset() is None:
        raise ValueError("fetched_at must be timezone-aware")

    header_index = next(
        (i for i, row in enumerate(parser.rows)
         if len(row) >= 3 and row[0].casefold() == "señal"
         and row[1].casefold() == "valor" and row[2].casefold() == "fecha"),
        None,
    )
    observations = []
    historical_statistics = _historical_statistics(parser)
    variable_rules = (
        ("altura de nieve", "snow_depth", "cm"),
        ("equivalente en agua", "snow_water_equivalent", "mm"),
        ("temperatura ambiente", "air_temperature", "C"),
        ("presion atmosferica", "atmospheric_pressure", "mbar"),
        ("presión atmosférica", "atmospheric_pressure", "mbar"),
    )
    if header_index is not None:
        for row in parser.rows[header_index + 1:header_index + 5]:
            if len(row) < 3:
                continue
            label = row[0].casefold()
            matched = next((rule for rule in variable_rules if rule[0] in label), None)
            if not matched:
                continue
            _, variable, expected_unit = matched
            value_cell = row[1].strip()
            timestamp_local, timestamp_utc = _parse_timestamp(row[2])
            number = None
            if value_cell and value_cell not in {"-", "—", "ND", "N/D"}:
                parsed = NUMBER.search(value_cell)
                if parsed:
                    number = float(parsed.group(1).replace(",", "."))
            observations.append({
                "variable": variable,
                "value": number,
                "unit": expected_unit,
                "valid_at_local": timestamp_local,
                "valid_at_utc": timestamp_utc,
                "status": "SOURCE_REPORTED" if number is not None else "UNAVAILABLE",
                "measurement_support": "SAIH_TELENIVOMETER_STATION",
            })

    return {
        "source": "SAIH_EBRO_TELENIVOMETER",
        "source_owner": "Confederación Hidrográfica del Ebro",
        "station_id": station["station_id"],
        "station_name": station["name"],
        "source_url": station["url"],
        "fetched_at": fetched_at.astimezone(timezone.utc).isoformat(),
        "timestamp_timezone_assumption": "Europe/Madrid local station time; source page does not explicitly state timezone",
        "status": "AVAILABLE" if any(item["value"] is not None for item in observations) else "HISTORICAL_ONLY" if historical_statistics else "NO_VALUES_REPORTED",
        "observations": observations,
        "historical_statistics": historical_statistics,
        "historical_access_url": "https://www.saihebro.com/datos/graficas",
        "limitations": [
            "station observations represent the telenivometer point, not individual pistes",
            "empty source cells remain unavailable and are never coerced to zero",
            "the page's historical statistics are not a complete raw time series",
        ],
    }


_cache: dict[str, dict] = {}
_locks: dict[str, asyncio.Lock] = {}


async def fetch_saih_telenivometer(station: dict, *, force_refresh: bool = False) -> dict:
    station_id = station["station_id"]
    now = time.monotonic()
    cached = _cache.get(station_id)
    if not force_refresh and cached and now < cached["expires"]:
        result = copy.deepcopy(cached["payload"])
        result["served_from_cache"] = True
        return result
    lock = _locks.setdefault(station_id, asyncio.Lock())
    async with lock:
        now = time.monotonic()
        cached = _cache.get(station_id)
        if not force_refresh and cached and now < cached["expires"]:
            result = copy.deepcopy(cached["payload"])
            result["served_from_cache"] = True
            return result
        try:
            canonical_url = station["url"]
            parsed_url = urlparse(canonical_url)
            path = parsed_url.path
            hosts = ("www.saihebro.com", "desktop2.saihebro.com", "webapp.1.saihebro.com")
            last_error = None
            async with httpx.AsyncClient(
                timeout=TIMEOUT, follow_redirects=True,
                headers={"User-Agent": "NivoFusion-Pyrenees/0.6.1 (public SAIH data)"},
            ) as client:
                for host in hosts:
                    candidate_url = f"{parsed_url.scheme}://{host}{path}"
                    try:
                        response = await client.get(candidate_url)
                        response.raise_for_status()
                        if station_id not in response.text and station["name"].casefold() not in response.text.casefold():
                            continue
                        payload = parse_saih_telenivometer_page(
                            response.text, {**station, "url": candidate_url},
                        )
                        payload["source_url"] = canonical_url
                        payload["fetched_url"] = candidate_url
                        payload["http_status"] = response.status_code
                        payload["served_from_cache"] = False
                        if payload["status"] in {"AVAILABLE", "HISTORICAL_ONLY"}:
                            _cache[station_id] = {
                                "expires": time.monotonic() + CACHE_TTL_SECONDS,
                                "payload": copy.deepcopy(payload),
                            }
                        return payload
                    except httpx.HTTPError as exc:
                        last_error = exc
                        continue
            return {
                "source": "SAIH_EBRO_TELENIVOMETER",
                "source_owner": "Confederación Hidrográfica del Ebro",
                "station_id": station_id,
                "station_name": station["name"],
                "source_url": canonical_url,
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "status": "UNAVAILABLE",
                "observations": [],
                "historical_statistics": [],
                "served_from_cache": False,
                "limitations": [
                    "official public station pages could not be fetched from the canonical host or its documented service mirrors",
                    "no fallback values are synthesized",
                ],
                "fetch_error_type": type(last_error).__name__ if last_error else None,
            }
        except httpx.HTTPError:
            return {
                "source": "SAIH_EBRO_TELENIVOMETER",
                "source_owner": "Confederación Hidrográfica del Ebro",
                "station_id": station_id,
                "station_name": station["name"],
                "source_url": station["url"],
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "status": "UNAVAILABLE",
                "observations": [],
                "served_from_cache": False,
                "limitations": ["public station page could not be fetched; no fallback values are synthesized"],
            }


async def fetch_saih_telenivometers(*, force_refresh: bool = False) -> dict:
    inventory = load_saih_snow_stations()
    results = await asyncio.gather(*[
        fetch_saih_telenivometer(station, force_refresh=force_refresh)
        for station in inventory["stations"]
    ])
    return {
        "source": "SAIH_EBRO_TELENIVOMETER_NETWORK",
        "source_owner": inventory["source_owner"],
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "station_count": len(results),
        "stations": results,
        "notice": "Point observations only. Coordinates remain in source-reported UTM zone 30 because datum/EPSG is not specified.",
    }
