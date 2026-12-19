#!/usr/bin/env python3
"""Read-only live probe of official SAIH Ebro snow-telenivometer station pages."""
from __future__ import annotations
import asyncio, json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.saih_telenivometers import fetch_saih_telenivometers


async def main():
    payload = await fetch_saih_telenivometers(force_refresh=True)
    compact = {
        "source": payload.get("source"),
        "fetched_at": payload.get("fetched_at"),
        "station_count": payload.get("station_count"),
        "stations": [],
        "notice": payload.get("notice"),
    }
    for station in payload.get("stations", []):
        compact["stations"].append({
            "station_id": station.get("station_id"),
            "station_name": station.get("station_name"),
            "status": station.get("status"),
            "source_url": station.get("source_url"),
            "fetched_at": station.get("fetched_at"),
            "observations": station.get("observations", []),
            "historical_statistics": station.get("historical_statistics", []),
            "limitations": station.get("limitations", []),
        })
    output = Path("artifacts/saih-telenivometer-live-probe.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(compact, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "source": compact["source"],
        "station_count": compact["station_count"],
        "stations": [{
            "station_id": x["station_id"], "status": x["status"],
            "observation_count": len(x["observations"]),
            "non_null_observation_count": sum(o.get("value") is not None for o in x["observations"]),
            "historical_statistic_count": len(x["historical_statistics"]),
            "fetched_at": x["fetched_at"],
        } for x in compact["stations"]],
        "output": str(output),
    }, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())
