from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MVP_ROOT = ROOT / "mvp"
sys.path.insert(0, str(MVP_ROOT))

import server  # noqa: E402


async def main() -> None:
    result = await server.refresh_all()
    contracts = {name: server.read_contract(name) for name in server.CONTRACTS}
    readiness = server.readiness_snapshot()
    summary = {
        "refresh": result,
        "readiness": readiness,
        "contracts": {
            name: {
                "status": payload.get("status"),
                "generated_at": payload.get("generated_at"),
            }
            for name, payload in contracts.items()
        },
        "snapshot_dir": str(server.DATA_ROOT),
        "refresh_interval_seconds": server.REFRESH_INTERVAL_SECONDS,
    }
    print(json.dumps(summary, ensure_ascii=False, allow_nan=False, indent=2))
    if not readiness.get("data_ready"):
        raise RuntimeError("FREE_MVP_NOT_READY: " + json.dumps(readiness, ensure_ascii=False, allow_nan=False))
    if len(contracts) != 8:
        raise RuntimeError("expected_eight_contracts")
    if any(not isinstance(payload, dict) for payload in contracts.values()):
        raise RuntimeError("invalid_contract_payload")


if __name__ == "__main__":
    asyncio.run(main())
