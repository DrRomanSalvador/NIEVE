"""Read-only, provenance-preserving snapshot of the public CHE ERHIN weekly report."""
from __future__ import annotations

import json
from pathlib import Path

_SNAPSHOT_FILENAME = "che_erhin_weekly_2026_12_14.json"


def resolve_snapshot_path(module_file: str | Path = __file__, *, exists=None) -> Path:
    """Resolve the repository data path both locally and in the slim runtime image.

    In a source checkout the repository root is parents[2]. The Docker image
    places the module at /app/app and the data directory at /app/data, making
    parents[1] the runtime root. Prefer the first existing candidate.
    """
    module_path = Path(module_file).resolve()
    check = exists or (lambda candidate: candidate.is_file())
    for parent_index in (2, 1):
        candidate = module_path.parents[parent_index] / "data" / _SNAPSHOT_FILENAME
        if check(candidate):
            return candidate
    return module_path.parents[2] / "data" / _SNAPSHOT_FILENAME


_DATA = resolve_snapshot_path()


def load_che_erhin_weekly_snapshot() -> dict:
    try:
        payload = json.loads(_DATA.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError("che_erhin_weekly_snapshot_unavailable_or_invalid") from exc
    if payload.get("schema_version") != "1.0" or payload.get("source_id") != "CHE_ERHIN_WEEKLY_REPORTS":
        raise RuntimeError("che_erhin_weekly_snapshot_identity_invalid")
    if payload.get("provenance", {}).get("data_class") != "MODEL_OUTPUT":
        raise RuntimeError("che_erhin_weekly_model_provenance_missing")
    records = payload.get("records")
    if not isinstance(records, list) or not records:
        raise RuntimeError("che_erhin_weekly_records_missing")
    seen = set()
    for row in records:
        point_id = row.get("control_point_id")
        if not isinstance(point_id, int) or point_id in seen:
            raise RuntimeError("che_erhin_weekly_control_point_invalid_or_duplicate")
        seen.add(point_id)
        for key in ("snow_reserve_hm3", "controlled_inflows_hm3",
                    "forecast_snow_variation_7d_hm3", "forecast_inflow_variation_7d_hm3"):
            value = row.get(key)
            if not isinstance(value, (int, float)):
                raise RuntimeError("che_erhin_weekly_numeric_value_missing")
    return payload


def che_erhin_weekly_summary(payload: dict | None = None) -> dict:
    payload = payload or load_che_erhin_weekly_snapshot()
    return {
        "source_id": payload["source_id"],
        "source_owner": payload["source_owner"],
        "source_url": payload["source_url"],
        "report_date": payload["report_date"],
        "published_at": payload["published_at"],
        "model": payload["model"],
        "model_inputs_note": payload["model_inputs_note"],
        "spatial_support": payload["spatial_support"],
        "units": payload["units"],
        "records": payload["records"],
        "provenance": payload["provenance"],
        "limitations": payload["limitations"],
        "notice": "Regional hydrological model outputs; not measured snow depth/SWE at Panticosa or individual pistes.",
    }
