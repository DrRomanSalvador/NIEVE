"""Official Aragón avalanche bulletin acquisition through the public ALBINA API.

The bulletin is regional expert information. It is never mapped to an individual
piste, converted to snow depth, or blended into numerical weather forecasts.
"""
from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from typing import Any
from xml.etree import ElementTree as ET

import httpx
from fastapi import APIRouter

SOURCE_ID = "ARAGON_AVALANCHE_BULLETIN"
ALBINA_API_BASE = "https://api.avalanche.report/albina/api"
LATEST_URL = f"{ALBINA_API_BASE}/bulletins/latest"
CAAML_URL = f"{ALBINA_API_BASE}/bulletins/caaml"
REGION_ID = "XA"
LANGUAGE = "es"
TIMEOUT = httpx.Timeout(15.0, connect=5.0)
MAX_XML_BYTES = 2 * 1024 * 1024

router = APIRouter(tags=["avalanche"])


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].split(":")[-1]


def _first_text(node: ET.Element, names: set[str]) -> str | None:
    for child in node.iter():
        if _local_name(child.tag) in names and child.text and child.text.strip():
            return child.text.strip()
    return None


def _refs(node: ET.Element, name: str) -> list[str]:
    values: list[str] = []
    for child in node.iter():
        if _local_name(child.tag) != name:
            continue
        value = next((v for k, v in child.attrib.items() if _local_name(k) == "href"), None)
        if value:
            values.append(value.rsplit("#", 1)[-1])
        elif child.text and child.text.strip():
            values.append(child.text.strip())
    return list(dict.fromkeys(values))


def _elevation(node: ET.Element) -> dict[str, str | None] | None:
    elevation = next((x for x in node.iter() if _local_name(x.tag) == "elevation"), None)
    if elevation is None:
        return None
    return {
        "lower_bound": _first_text(elevation, {"lowerBound"}),
        "upper_bound": _first_text(elevation, {"upperBound"}),
        "uom": next((v for k, v in elevation.attrib.items() if _local_name(k) == "uom"), None),
    }


def _aspects(node: ET.Element) -> list[str]:
    return list(dict.fromkeys(
        child.text.strip()
        for child in node.iter()
        if _local_name(child.tag) == "aspect" and child.text and child.text.strip()
    ))


def _bulletin_record(node: ET.Element) -> dict[str, Any]:
    valid_time = next((x for x in node.iter() if _local_name(x.tag) == "validTime"), None)
    validity: dict[str, str | None] = {"start": None, "end": None}
    if valid_time is not None:
        validity["start"] = _first_text(valid_time, {"startTime", "beginPosition", "startPosition"})
        validity["end"] = _first_text(valid_time, {"endTime", "endPosition"})

    ratings = []
    for item in node.iter():
        if _local_name(item.tag) not in {"DangerRating", "dangerRating"}:
            continue
        rating = _first_text(item, {"mainValue"})
        if rating is not None:
            ratings.append({
                "danger_level": rating,
                "elevation_refs": _refs(item, "validElevation"),
                "aspect_refs": _refs(item, "validAspect"),
                "elevation": _elevation(item),
                "aspects": _aspects(item),
                "valid_time_period": _first_text(item, {"validTimePeriod"}),
            })

    problems = []
    for item in node.iter():
        if _local_name(item.tag) not in {"AvProblem", "avalancheProblem"}:
            continue
        problems.append({
            "problem_type": _first_text(item, {"problemType", "type"}),
            "elevation_refs": _refs(item, "validElevation"),
            "aspect_refs": _refs(item, "validAspect"),
            "elevation": _elevation(item),
            "aspects": _aspects(item),
            "size": _first_text(item, {"avalancheSize", "size"}),
            "valid_time_period": _first_text(item, {"validTimePeriod"}),
        })

    region_ids = [
        value
        for child in node.iter()
        if _local_name(child.tag) == "region"
        for key, value in child.attrib.items()
        if _local_name(key) == "regionID"
    ]
    return {
        "validity": validity,
        "danger_ratings": ratings,
        "avalanche_problems": problems,
        "region_refs": _refs(node, "locRef"),
        "region_ids": list(dict.fromkeys(region_ids)),
    }

def parse_aragon_avalanche_caaml(
    xml_text: str,
    *,
    fetched_at: datetime | None = None,
    source_url: str = CAAML_URL,
) -> dict[str, Any]:
    """Parse only CAAML fields whose meaning is explicit in the source XML."""
    fetched_at = fetched_at or datetime.now(timezone.utc)
    if fetched_at.tzinfo is None or fetched_at.utcoffset() is None:
        raise ValueError("fetched_at_must_be_timezone_aware")
    encoded = xml_text.encode("utf-8")
    if not encoded or len(encoded) > MAX_XML_BYTES:
        raise ValueError("aragon_caaml_payload_size_invalid")
    if re.search(r"<!\s*(DOCTYPE|ENTITY)", xml_text, flags=re.IGNORECASE):
        raise ValueError("aragon_caaml_dtd_not_allowed")
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise ValueError("aragon_caaml_xml_invalid") from exc

    bulletin_nodes = [node for node in root.iter() if _local_name(node.tag) == "Bulletin"]
    bulletins = [_bulletin_record(node) for node in bulletin_nodes]
    has_semantic_content = any(
        item["danger_ratings"] or item["avalanche_problems"] for item in bulletins
    )
    return {
        "source": SOURCE_ID,
        "source_url": source_url,
        "format": "CAAML_XML",
        "fetched_at": fetched_at.astimezone(timezone.utc).isoformat(),
        "payload_sha256": hashlib.sha256(encoded).hexdigest(),
        "status": "AVAILABLE" if has_semantic_content else "NO_USABLE_BULLETIN_CONTENT",
        "scope": "REGIONAL_ARAGON_AVALANCHE_BULLETIN",
        "bulletins": bulletins,
        "limitations": [
            "regional expert avalanche forecast; not a piste-specific hazard assessment",
            "CAAML elevation and aspect references are retained as source references, not converted to terrain bands",
            "no snow depth, SWE, or meteorological forcing is inferred from danger ratings",
            "missing or unpublished bulletin content is unavailable, never zero",
        ],
    }


def _source_error_code(exc: Exception) -> tuple[str, int | None]:
    """Return a bounded diagnostic without exposing request headers or credentials."""
    if isinstance(exc, httpx.HTTPStatusError):
        return f"SOURCE_HTTP_{exc.response.status_code}", exc.response.status_code
    if isinstance(exc, httpx.TimeoutException):
        return "SOURCE_TIMEOUT", None
    if isinstance(exc, httpx.RequestError):
        return "SOURCE_TRANSPORT_ERROR", None
    if isinstance(exc, UnicodeError):
        return "SOURCE_ENCODING_ERROR", None
    if isinstance(exc, ValueError):
        code = str(exc)
        if code in {
            "aragon_caaml_payload_size_invalid",
            "aragon_caaml_dtd_not_allowed",
            "aragon_caaml_xml_invalid",
            "aragon_latest_date_missing_or_invalid",
        }:
            return code.upper(), None
    return "SOURCE_FETCH_OR_PARSE_ERROR", None


async def fetch_aragon_avalanche_bulletin(*, force_refresh: bool = False) -> dict[str, Any]:
    del force_refresh  # The endpoint is fetched on demand; persistence/cache belongs to ingestion orchestration.
    try:
        async with httpx.AsyncClient(
            timeout=TIMEOUT,
            follow_redirects=True,
            headers={"User-Agent": "NivoFusion-Pyrenees/1.0 (public Aragón avalanche bulletin)"},
        ) as client:
            latest_response = await client.get(LATEST_URL)
            latest_response.raise_for_status()
            latest = latest_response.json()
            latest_value = latest.get("date") if isinstance(latest, dict) else None
            if not isinstance(latest_value, str) or not re.match(r"^\d{4}-\d{2}-\d{2}", latest_value):
                raise ValueError("aragon_latest_date_missing_or_invalid")
            bulletin_date = latest_value[:10]

            response = await client.get(
                CAAML_URL,
                params={"date": bulletin_date, "regions": REGION_ID, "lang": LANGUAGE},
                headers={"Accept": "application/xml"},
            )
            response.raise_for_status()
            if len(response.content) > MAX_XML_BYTES:
                raise ValueError("aragon_caaml_payload_size_invalid")
            payload = parse_aragon_avalanche_caaml(
                response.text,
                source_url=str(response.url),
            )
            payload["bulletin_date"] = bulletin_date
            payload["latest_endpoint"] = LATEST_URL
            payload["latest_http_status"] = latest_response.status_code
            payload["http_status"] = response.status_code
            payload["region_id"] = REGION_ID
            return payload
    except (httpx.HTTPError, UnicodeError, ValueError) as exc:
        error_code, http_status = _source_error_code(exc)
        return {
            "source": SOURCE_ID,
            "source_url": CAAML_URL,
            "latest_endpoint": LATEST_URL,
            "format": "CAAML_XML",
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "status": "UNAVAILABLE",
            "error_code": error_code,
            "http_status": http_status,
            "scope": "REGIONAL_ARAGON_AVALANCHE_BULLETIN",
            "bulletins": [],
            "limitations": ["official ALBINA API fetch or CAAML parsing failed; no fallback values are synthesized"],
        }


@router.get("/api/v1/avalanche/aragon")
async def get_aragon_avalanche_bulletin():
    return await fetch_aragon_avalanche_bulletin()
