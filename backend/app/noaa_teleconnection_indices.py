"""NOAA CPC daily tropospheric teleconnection indices.

These indices are large-scale circulation covariates, not stratospheric-vortex
diagnostics and not deterministic regional snowfall predictors.
"""
from __future__ import annotations

import asyncio
import csv
import hashlib
import io
from datetime import date, datetime, timezone
from typing import Any

import httpx

BASE = "https://ftp.cpc.ncep.noaa.gov/cwlinks"
SERIES = {
    "AO": ("norm.daily.ao.cdas.z1000.19500101_current.csv", "ao_index_cdas"),
    "NAO": ("norm.daily.nao.cdas.z500.19500101_current.csv", "nao_index_cdas"),
    "PNA": ("norm.daily.pna.cdas.z500.19500101_current.csv", "pna_index_cdas"),
}
TIMEOUT = httpx.Timeout(30.0, connect=8.0)
MAX_BYTES = 5 * 1024 * 1024


def parse_daily_index_csv(text: str, value_column: str) -> list[dict[str, Any]]:
    """Parse CPC's year/month/day/index CSV; missing sentinels are omitted, not zero."""
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    if not reader.fieldnames:
        raise ValueError("noaa_index_csv_header_missing")
    columns = {name.strip().lower(): name for name in reader.fieldnames if name}
    required = {"year", "month", "day", value_column.lower()}
    if not required.issubset(columns):
        raise ValueError("noaa_index_csv_columns_missing")
    rows: list[dict[str, Any]] = []
    for row in reader:
        try:
            year = int(row[columns["year"]])
            month = int(row[columns["month"]])
            day = int(row[columns["day"]])
            raw_value = row[columns[value_column.lower()]].strip()
            value = float(raw_value)
            observed_on = date(year, month, day)
        except (TypeError, ValueError, KeyError):
            continue
        if not (-10.0 <= value <= 10.0):
            continue
        rows.append({"date": observed_on.isoformat(), "value": value})
    rows.sort(key=lambda item: item["date"])
    if not rows:
        raise ValueError("noaa_index_csv_has_no_valid_rows")
    if len({item["date"] for item in rows}) != len(rows):
        raise ValueError("noaa_index_csv_duplicate_dates")
    return rows


async def fetch_noaa_teleconnection_indices() -> dict[str, Any]:
    """Fetch complete daily AO/NAO/PNA archives from NOAA CPC."""
    headers = {"User-Agent": "NIEVE/1.0 (+https://github.com/aramonnieve/NIEVE)"}
    async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True, headers=headers) as client:
        async def fetch_one(index: str, filename: str, value_column: str):
            url = f"{BASE}/{filename}"
            response = await client.get(url)
            response.raise_for_status()
            raw = response.content
            if not raw or len(raw) > MAX_BYTES:
                raise ValueError(f"noaa_{index.lower()}_payload_size_invalid")
            text = raw.decode("utf-8-sig")
            rows = parse_daily_index_csv(text, value_column)
            return index, {
                "source_url": url,
                "payload_sha256": hashlib.sha256(raw).hexdigest(),
                "raw_bytes": len(raw),
                "count": len(rows),
                "first_date": rows[0]["date"],
                "last_date": rows[-1]["date"],
                "values": rows,
            }

        fetched = await asyncio.gather(*[
            fetch_one(index, filename, value_column)
            for index, (filename, value_column) in SERIES.items()
        ])
    indices = dict(fetched)
    latest_dates = [item["last_date"] for item in indices.values()]
    retrieved_at = datetime.now(timezone.utc).isoformat()
    latest_common_date = min(latest_dates)
    age_days = (date.today() - date.fromisoformat(latest_common_date)).days
    return {
        "source": "NOAA_CPC_DAILY_TELECONNECTION_INDICES",
        "status": "AVAILABLE",
        "retrieved_at": retrieved_at,
        "temporal_resolution": "daily",
        "indices": indices,
        "latest_common_date": latest_common_date,
        "age_days": age_days,
        "scientific_scope": "TROPOSPHERIC_TELECONNECTION_COVARIATES",
        "not_included": [
            "10 hPa zonal-mean wind or formal major-SSW detection",
            "polar-cap geopotential/temperature diagnostics",
            "regional Pyrenees snowfall prediction",
            "avalanche danger or slope-specific prediction",
        ],
        "limitations": [
            "AO/NAO/PNA are tropospheric circulation indices, not direct stratospheric vortex state variables",
            "historical index values are predictors only; predictive value must be tested by chronological out-of-sample hindcasts",
            "index archive recency is reported and must not be assumed current",
        ],
        "attribution": "NOAA Climate Prediction Center (CPC), daily teleconnection indices",
        "licence_status": "PUBLIC_DATA_TERMS_AND_COMMERCIAL_REUSE_REVIEW_REQUIRED",
    }
