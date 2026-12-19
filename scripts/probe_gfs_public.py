#!/usr/bin/env python3
"""Read-only NOAA GFS NOMADS availability probe for the Pyrenees.

Downloads one small 2 m temperature GRIB subset for a recent completed cycle.
It does not decode, normalize, persist or validate a forecast field.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode

import httpx

BASE = "https://nomads.ncep.noaa.gov"
LAT = 42.77
LON = -0.36


def candidate_cycles(now: datetime) -> list[tuple[str, str]]:
    candidates = []
    day = now.date()
    for offset in range(0, 3):
        current = day - timedelta(days=offset)
        for cycle in (18, 12, 6, 0):
            issued = datetime(current.year, current.month, current.day, cycle, tzinfo=timezone.utc)
            if issued <= now - timedelta(hours=6):
                candidates.append((current.strftime("%Y%m%d"), f"{cycle:02d}"))
    return sorted(candidates, key=lambda x: (x[0], x[1]), reverse=True)


async def main() -> int:
    output = Path("artifacts/gfs-live-probe.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    timeout = httpx.Timeout(45.0, connect=10.0)
    result = {"source_id": "NOAA_GFS_GEFS", "status": "UNAVAILABLE", "persisted": False,
              "decoded": False, "normalized": False, "coordinates": {"latitude": LAT, "longitude": LON}}
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        for date, cycle in candidate_cycles(datetime.now(timezone.utc)):
            directory = f"{BASE}/pub/data/nccf/com/gfs/prod/gfs.{date}/{cycle}/atmos/"
            filename = f"gfs.t{cycle}z.pgrb2.0p25.f006"
            try:
                listing = await client.get(directory)
                if listing.status_code != 200 or filename not in listing.text:
                    continue
                params = {
                    "file": filename,
                    "lev_2_m_above_ground": "on",
                    "var_TMP": "on",
                    "subregion": "",
                    "leftlon": "359.0",
                    "rightlon": "360.0",
                    "toplat": "43.5",
                    "bottomlat": "42.0",
                    "dir": f"/gfs.{date}/{cycle}/atmos",
                }
                response = await client.get(f"{BASE}/cgi-bin/filter_gfs_0p25.pl", params=params)
                response.raise_for_status()
                raw = response.content
                if len(raw) < 100 or not raw.startswith(b"GRIB") or not raw.endswith(b"7777"):
                    raise ValueError("nomads_response_not_complete_grib_message")
                target = Path("artifacts/gfs-pyrenees-2t-f006.grib2")
                target.write_bytes(raw)
                result.update({
                    "status": "DOWNLOAD_BYTES_VERIFIED",
                    "run_issued_at_utc": f"{date}T{cycle}:00:00Z",
                    "lead_hours": 6,
                    "parameter": "2t",
                    "level": "2 m above ground",
                    "source_url": directory + filename,
                    "download_url": str(response.url),
                    "bytes": len(raw),
                    "sha256": hashlib.sha256(raw).hexdigest(),
                    "raw_artifact": str(target),
                })
                break
            except (httpx.HTTPError, ValueError) as exc:
                result["last_error"] = type(exc).__name__
                continue
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "DOWNLOAD_BYTES_VERIFIED" else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
