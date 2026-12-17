#!/usr/bin/env python3
"""Optional ERA5-Land retrieval; requires CDS credentials and an explicit date."""
from __future__ import annotations

import hashlib
import os
import sys
from pathlib import Path


def main() -> int:
    required = ("CDSAPI_URL", "CDSAPI_KEY", "ERA5_DATE")
    missing = [key for key in required if not os.getenv(key)]
    if missing:
        print("NOT_CONFIGURED: missing " + ", ".join(missing))
        return 0
    date = os.environ["ERA5_DATE"]
    try:
        year, month, day = date.split("-")
        if len(year) != 4 or len(month) != 2 or len(day) != 2:
            raise ValueError("ERA5_DATE must be YYYY-MM-DD")
        import cdsapi
        target = Path("data/era5_land") / f"era5_land_{date}.grib"
        target.parent.mkdir(parents=True, exist_ok=True)
        client = cdsapi.Client(url=os.environ["CDSAPI_URL"], key=os.environ["CDSAPI_KEY"])
        client.retrieve("reanalysis-era5-land", {
            "product_type": ["reanalysis"],
            "variable": ["2m_temperature", "snow_depth", "snowfall", "snow_density"],
            "year": [year], "month": [month], "day": [day],
            "time": [f"{hour:02d}:00" for hour in range(24)],
            "area": [42.80, -0.40, 42.74, -0.32],
            "data_format": "grib",
            "download_format": "unarchived",
        }, str(target))
        digest = hashlib.sha256(target.read_bytes()).hexdigest()
        print(f"DOWNLOADED_CANDIDATE path={target} bytes={target.stat().st_size} sha256={digest}")
        print("NO_INTEGRADA: CRS, grid coverage, variable units and spatial extraction still require independent validation.")
        return 0
    except Exception as exc:
        print(f"DOWNLOAD_FAILED: {type(exc).__name__}: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
