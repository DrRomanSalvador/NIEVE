#!/usr/bin/env python3
"""Validate station CSV records; empty values remain None and are never imputed."""
import csv
import json
import sys
from pathlib import Path
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.phase5_schema import StationObservation


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: validate_station_observations.py observations.csv", file=sys.stderr)
        return 2
    path = Path(sys.argv[1])
    accepted, rejected = [], []
    with path.open(newline="", encoding="utf-8-sig") as handle:
        for line, row in enumerate(csv.DictReader(handle), start=2):
            payload = {key: (value if value != "" else None) for key, value in row.items()}
            for name in ("latitude", "longitude", "snow_depth_cm", "snow_density_kg_m3", "liquid_water_content"):
                if payload.get(name) is not None:
                    try:
                        payload[name] = float(payload[name])
                    except (TypeError, ValueError):
                        pass
            try:
                accepted.append(StationObservation.model_validate(payload).model_dump(mode="json"))
            except ValidationError as exc:
                rejected.append({"line": line, "errors": exc.errors(include_url=False)})
    print(json.dumps({"input": str(path), "accepted": len(accepted), "rejected": rejected}, ensure_ascii=False, indent=2))
    return 0 if not rejected else 1


if __name__ == "__main__":
    raise SystemExit(main())
