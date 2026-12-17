"""Official Aragón avalanche bulletin acquisition (CAAML XML).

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
SOURCE_URL = "https://static-aludes.aragon.es/bulletins/latest/ES-CT-L_es.xml"
TIMEOUT = httpx.Timeout(12.0, connect=5.0)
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


def _bulletin_record(node: ET.Element) -> dict[str, Any]:
    valid_time = next((x for x in node.iter() if _local_name(x.tag) == "validTime"), None)
    validity: dict[str, str | None] = {"start": None, "end": None}
    if valid_time is not None:
        validity["start"] = _first_text(valid_time, {"beginPosition", "startPosition"})
        validity["end"] = _first_text(valid_time, {"endPosition"})

    ratings = []
    for item in node.iter():
        if _local_name(item.tag) != "DangerRating":
            continue
        rating = _first_text(item, {"mainValue"})
        if rating is not None:
            ratings.append({
                "danger_level": rating,
                "elevation_refs": _refs(item, "validElevation"),
                "aspect_refs": _refs(item, "validAspect"),
            })

    problems = []
    for item in node.iter():
        if _local_name(item.tag) != "AvProblem":
            continue
        problem_type = _first_text(item, {"type"})
        problems.append({
            "problem_type": problem_type,
            "elevation_refs": _refs(item, "validElevation"),
            "aspect_refs": _refs(item, "validAspect"),
            "size": _first_text(item, {"avalancheSize", "size"}),
        })

    location_refs = _refs(node, "locRef")
    return {
        "validity": validity,
        "danger_ratings": ratings,
        "avalanche_problems": problems,
        "region_refs": location_refs,
    }


def parse_aragon_avalanche_caaml(
    xml_text: str, *, fetched_at: datetime | None = None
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
        "source_url": SOURCE_URL,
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


async def fetch_aragon_avalanche_bulletin(*, force_refresh: bool = False) -> dict[str, Any]:
    del force_refresh  # The endpoint is fetched on demand; persistence/cache belongs to ingestion orchestration.
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True,
                                     headers={"User-Agent": "NivoFusion-Pyrenees/1.0 (public Aragón avalanche bulletin)"}) as client:
            response = await client.get(SOURCE_URL)
            response.raise_for_status()
            if len(response.content) > MAX_XML_BYTES:
                raise ValueError("aragon_caaml_payload_size_invalid")
            payload = parse_aragon_avalanche_caaml(response.text)
            payload["http_status"] = response.status_code
            return payload
    except httpx.HTTPStatusError as exc:
        return {
            "source": SOURCE_ID,
            "source_url": SOURCE_URL,
            "format": "CAAML_XML",
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "status": "UNAVAILABLE",
            "scope": "REGIONAL_ARAGON_AVALANCHE_BULLETIN",
            "bulletins": [],
            "http_status": exc.response.status_code,
            "error_type": "http_status_error",
            "limitations": ["official bulletin returned a non-success HTTP status; no fallback values are synthesized"],
        }
    except (httpx.HTTPError, UnicodeError, ValueError) as exc:
        return {
            "source": SOURCE_ID,
            "source_url": SOURCE_URL,
            "format": "CAAML_XML",
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "status": "UNAVAILABLE",
            "scope": "REGIONAL_ARAGON_AVALANCHE_BULLETIN",
            "bulletins": [],
            "error_type": type(exc).__name__,
            "limitations": ["official bulletin fetch or CAAML parsing failed; no fallback values are synthesized"],
        }


@router.get("/api/v1/avalanche/aragon")
async def get_aragon_avalanche_bulletin():
    return await fetch_aragon_avalanche_bulletin()
