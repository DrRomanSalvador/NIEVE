"""Validated access to digitized public ERHIN field-campaign observations."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

_DEFAULT_REGISTRY = Path(__file__).resolve().parents[2] / "data" / "erhin_field_campaign_2013_2014.json"
DATASET_PATH = Path(os.getenv("ERHIN_FIELD_DATASET_PATH", str(_DEFAULT_REGISTRY)))


def load_erhin_field_campaigns() -> dict[str, Any]:
    try:
        payload = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError("erhin_field_dataset_unavailable_or_invalid") from exc
    if payload.get("schema_version") != "1.0" or payload.get("source_id") != "MITECO_ERHIN_FIELD_CAMPAIGN_2013_2014":
        raise RuntimeError("erhin_field_dataset_identity_invalid")
    campaigns = payload.get("campaigns")
    if not isinstance(campaigns, list) or not campaigns:
        raise RuntimeError("erhin_field_dataset_campaigns_missing")
    seen_campaigns: set[str] = set()
    for campaign in campaigns:
        if not isinstance(campaign, dict) or not campaign.get("campaign_id") or not campaign.get("measured_at"):
            raise RuntimeError("erhin_campaign_metadata_missing")
        if campaign["campaign_id"] in seen_campaigns:
            raise RuntimeError("erhin_duplicate_campaign_id")
        seen_campaigns.add(campaign["campaign_id"])
        observations = campaign.get("observations")
        if not isinstance(observations, list) or not observations:
            raise RuntimeError("erhin_campaign_observations_missing")
        seen_sites: set[str] = set()
        for row in observations:
            if not isinstance(row, dict) or not row.get("station_code") or not row.get("basin"):
                raise RuntimeError("erhin_observation_identity_missing")
            if row["station_code"] in seen_sites:
                raise RuntimeError("erhin_duplicate_station_in_campaign")
            seen_sites.add(row["station_code"])
            status = row.get("observation_status")
            if status == "MEASURED":
                value = row.get("snow_depth_cm")
                if not isinstance(value, (int, float)) or value <= 0:
                    raise RuntimeError("erhin_measured_depth_invalid")
            elif status == "UNREAD":
                if row.get("snow_depth_cm") is not None or row.get("source_value_cm") != -10:
                    raise RuntimeError("erhin_unread_marker_invalid")
            elif status == "NO_SNOW_WITH_SNOW_ABOVE":
                if row.get("snow_depth_cm") is not None or row.get("source_value_cm") != -1:
                    raise RuntimeError("erhin_no_snow_above_marker_invalid")
            elif status == "NO_SNOW_AT_STAKE":
                if row.get("snow_depth_cm") != 0 or row.get("source_value_cm") != 0:
                    raise RuntimeError("erhin_zero_snow_marker_invalid")
            else:
                raise RuntimeError("erhin_observation_status_invalid")
    return payload


def erhin_field_campaign_summary(payload: dict[str, Any], *, basin: str | None = None) -> dict[str, Any]:
    campaigns = []
    for campaign in payload["campaigns"]:
        rows = campaign["observations"]
        if basin:
            rows = [row for row in rows if basin.casefold() in row["basin"].casefold()]
        campaigns.append({
            "campaign_id": campaign["campaign_id"],
            "measured_at": campaign["measured_at"],
            "report_number": campaign["report_number"],
            "observation_count": len(rows),
            "observations": rows,
        })
    return {
        "source_id": payload["source_id"],
        "source_owner": payload["source_owner"],
        "source_urls": payload["source_urls"],
        "source_status": payload["source_status"],
        "units": payload["units"],
        "spatial_support": payload["spatial_support"],
        "measurement_semantics": payload["source_measurement_semantics"],
        "campaigns": campaigns,
        "basin_summaries": [
            item for item in payload.get("basin_summaries", [])
            if not basin or basin.casefold() in item["basin"].casefold()
        ],
        "notice": "Historical field observations at named ERHIN sites are not measurements on individual ski pistes and are marked provisional in the original reports. Basin VAFN summaries are ASTER model outputs, not field measurements.",
    }
