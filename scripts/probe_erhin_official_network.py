#!/usr/bin/env python3
"""Read-only live probe of the official MITECO ERHIN GIS inventory.

Delegates access control, robots.txt checks, URL allowlisting and GML parsing
to the production source adapter. No direct download bypass is performed.
"""
from __future__ import annotations

import asyncio
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.miteco_erhin_gis import fetch_miteco_erhin_gis_inventory


async def main() -> None:
    payload = await fetch_miteco_erhin_gis_inventory(force_refresh=True)
    output = Path("artifacts/erhin_gis_inventory_probe.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": payload.get("status"),
        "source_id": payload.get("source_id"),
        "datasets_discovered": payload.get("datasets_discovered"),
        "datasets_parsed": payload.get("datasets_parsed"),
        "datasets_blocked_by_robots": payload.get("datasets_blocked_by_robots"),
        "datasets": [{
            "dataset": item.get("dataset"),
            "status": item.get("status", "PARSED"),
            "feature_count": item.get("feature_count", 0),
            "crs": item.get("crs", []),
            "sha256": item.get("sha256"),
        } for item in payload.get("datasets", [])],
        "output": str(output),
        "notice": payload.get("notice"),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
