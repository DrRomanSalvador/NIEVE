#!/usr/bin/env python3
"""Read-only AEMET OpenData conventional-station observation probe.

The API exposes recent observations, not a historical archive. Snow-related
fields are discovered by their raw key names; no units or semantics are
assumed until the official schema is captured.
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

BASE = "https://opendata.aemet.es/opendata/api/observacion/convencional/datos/estacion"
STATIONS = ("9445L", "9451F")


def extract_snow_related_fields(payload) -> dict:
    records = payload if isinstance(payload, list) else (
        payload.get("records", []) if isinstance(payload, dict) else []
    )
    keys = sorted({
        str(key)
        for record in records if isinstance(record, dict)
        for key in record
        if str(key).lower() == "nie" or any(token in str(key).lower() for token in ("nieve", "snow", "espesor"))
    })
    values = []
    for record in records:
        if not isinstance(record, dict):
            continue
        selected = {key: record.get(key) for key in keys if key in record}
        if selected:
            values.append({
                "station_id": record.get("idema"),
                "observed_at": record.get("fint"),
                "raw_snow_related_fields": selected,
            })
    return {
        "record_count": len(records),
        "snow_related_field_names": keys,
        "snow_related_record_count": len(values),
        "snow_related_records": values,
    }


def main() -> int:
    import requests

    output = Path("artifacts/aemet-conventional-snow-depth-probe.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    api_key = os.getenv("AEMET_API_KEY", "").strip()
    report = {
        "status": "NOT_CONFIGURED" if not api_key else "PENDING",
        "source": "AEMET OpenData conventional station observations",
        "endpoint": BASE,
        "station_ids": list(STATIONS),
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "data_class": "OFFICIAL_CONVENTIONAL_STATION_OBSERVATIONS",
        "historical_archive_available_from_this_endpoint": False,
        "results": [],
        "credential_value_logged": False,
    }
    if not api_key:
        report["note"] = "AEMET_API_KEY is not configured; no request was made."
    else:
        for station_id in STATIONS:
            result = {"station_id": station_id, "status": "REQUEST_FAILED"}
            try:
                response = requests.get(
                    f"{BASE}/{station_id}",
                    params={"api_key": api_key},
                    timeout=45,
                )
                result["metadata_http_status"] = response.status_code
                response.raise_for_status()
                metadata = response.json()
                result["metadata_status"] = metadata.get("estado")
                result["description"] = metadata.get("descripcion")
                data_url = metadata.get("datos")
                if not data_url:
                    result["status"] = "NO_DATA_URL"
                else:
                    data_response = requests.get(data_url, timeout=60)
                    result["data_http_status"] = data_response.status_code
                    data_response.raise_for_status()
                    result["data_sha256"] = hashlib.sha256(data_response.content).hexdigest()
                    payload = data_response.json()
                    result.update(extract_snow_related_fields(payload))
                    result["status"] = (
                        "SNOW_RELATED_FIELDS_FOUND"
                        if result["snow_related_field_names"] else "NO_SNOW_RELATED_FIELDS_IN_RESPONSE"
                    )
            except requests.RequestException as exc:
                result["status"] = "REQUEST_FAILED"
                result["error_type"] = type(exc).__name__
                if getattr(exc, "response", None) is not None:
                    result["http_error_status"] = exc.response.status_code
            except (ValueError, TypeError) as exc:
                result["status"] = "RESPONSE_PARSE_FAILED"
                result["error_type"] = type(exc).__name__
                result["detail"] = str(exc)[:300]
            report["results"].append(result)
        report["status"] = (
            "SNOW_RELATED_FIELDS_FOUND"
            if any(item.get("status") == "SNOW_RELATED_FIELDS_FOUND" for item in report["results"])
            else "QUERIED_NO_SNOW_FIELD_CONFIRMED"
        )
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": report["status"],
        "results": [{
            "station_id": item["station_id"],
            "status": item["status"],
            "snow_related_field_names": item.get("snow_related_field_names", []),
            "snow_related_record_count": item.get("snow_related_record_count", 0),
        } for item in report["results"]],
        "output": str(output),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
