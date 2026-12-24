"""Official Aragón avalanche bulletin acquisition (CAAML XML).

The bulletin is regional expert information. It is never mapped to an individual
piste, converted to snow depth, or blended into numerical weather forecasts.
"""
from __future__ import annotations

import hashlib
import os
import re
from datetime import datetime, timezone
from typing import Any
from xml.etree import ElementTree as ET

import httpx
from fastapi import APIRouter

SOURCE_ID = "ARAGON_AVALANCHE_BULLETIN"
SOURCE_URL = "https://static-aludes.aragon.es/bulletins/latest/ES-CT-L_es.xml"
SOURCE_URLS = (
    ("es", SOURCE_URL),
    ("en", "https://static-aludes.aragon.es/bulletins/latest/ES-CT-L_en.xml"),
    ("fr", "https://static-aludes.aragon.es/bulletins/latest/ES-CT-L_fr.xml"),
    ("ca", "https://static-aludes.aragon.es/bulletins/latest/ES-CT-L_ca.xml"),
    ("oc", "https://static-aludes.aragon.es/bulletins/latest/ES-CT-L_oc.xml"),
    ("de", "https://static-aludes.aragon.es/bulletins/latest/ES-CT-L_de.xml"),
    ("it", "https://static-aludes.aragon.es/bulletins/latest/ES-CT-L_it.xml"),
)
SOURCE_HOME_URL = "https://aludes.aragon.es/"
LEGAL_URL = "https://aludes.aragon.es/aviso-legal/"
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
        validity["end"] = _first_text(valid_time, {"endPosition", "endPosition"})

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
    xml_text: str | bytes, *, fetched_at: datetime | None = None,
    fallback_encoding: str | None = None, source_url: str = SOURCE_URL,
) -> dict[str, Any]:
    """Parse CAAML bytes using the XML declaration, without trusting HTTP text decoding."""
    fetched_at = fetched_at or datetime.now(timezone.utc)
    if fetched_at.tzinfo is None or fetched_at.utcoffset() is None:
        raise ValueError("fetched_at_must_be_timezone_aware")
    if isinstance(xml_text, bytes):
        encoded = xml_text
        if not encoded or len(encoded) > MAX_XML_BYTES:
            raise ValueError("aragon_caaml_payload_size_invalid")
        declaration = re.match(
            rb"\s*<\?xml\b[^>]*\bencoding\s*=\s*['\"]([^'\"]+)['\"]",
            encoded[:512],
            flags=re.IGNORECASE,
        )
        try:
            declared_encoding = declaration.group(1).decode("ascii") if declaration else None
            encoding = declared_encoding or fallback_encoding or "utf-8"
            safety_text = encoded.decode(encoding)
        except (LookupError, UnicodeError) as exc:
            raise ValueError("aragon_caaml_xml_encoding_invalid") from exc
        # Decode explicitly first; ElementTree then receives Unicode text and cannot
        # reinterpret the HTTP charset or raise a second decoding error.
        xml_source: str = safety_text
    elif isinstance(xml_text, str):
        safety_text = xml_text
        encoded = xml_text.encode("utf-8")
        if not encoded or len(encoded) > MAX_XML_BYTES:
            raise ValueError("aragon_caaml_payload_size_invalid")
        xml_source = xml_text
    else:
        raise ValueError("aragon_caaml_xml_invalid")
    if re.search(r"<!\s*(DOCTYPE|ENTITY)", safety_text, flags=re.IGNORECASE):
        raise ValueError("aragon_caaml_dtd_not_allowed")
    try:
        root = ET.fromstring(xml_source)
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


def _content_type_charset(content_type: str | None) -> str:
    """Extract a declared HTTP charset without decoding the response body."""
    match = re.search(
        r"(?:^|;)\s*charset\s*=\s*['\"]?([^;'\"]+)",
        content_type or "",
        flags=re.IGNORECASE,
    )
    return match.group(1).strip() if match else "utf-8"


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
            "aragon_caaml_xml_encoding_invalid",
        }:
            return code.upper(), None
    return "SOURCE_FETCH_OR_PARSE_ERROR", None


async def fetch_aragon_avalanche_bulletin(*, force_refresh: bool = False) -> dict[str, Any]:
    del force_refresh  # The endpoint is fetched on demand; persistence/cache belongs to ingestion orchestration.
    commercial_mode = os.getenv("PILOT_COMMERCIAL_MODE", "false").strip().lower() in {"1", "true", "yes", "on"}
    written_permission = os.getenv("ARAGON_AVALANCHE_COMMERCIAL_REUSE_AUTHORIZED", "false").strip().lower() in {"1", "true", "yes", "on"}
    if commercial_mode and not written_permission:
        return {
            "source": SOURCE_ID,
            "source_url": SOURCE_URL,
            "source_homepage": SOURCE_HOME_URL,
            "license_reference": LEGAL_URL,
            "format": "CAAML_XML",
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "status": "DISABLED",
            "commercial_reuse_authorized": written_permission,
            "commercial_reuse_status": "AUTHORIZED_BY_WRITTEN_PERMISSION" if written_permission else "NOT_AUTHORIZED",
            "runtime_mode": "COMMERCIAL",
            "error_code": "COMMERCIAL_REUSE_PERMISSION_REQUIRED",
            "scope": "REGIONAL_ARAGON_AVALANCHE_BULLETIN",
            "bulletins": [],
            "limitations": [
                "commercial reuse is disabled until prior express written authorization is obtained from the rights holder",
                "the official legal notice restricts reproduction and exploitation for commercial purposes without written authorization",
                "no avalanche danger level is inferred while the source is disabled",
            ],
        }
    stage = "http_client_initialization"
    response = None
    content_type = None
    content_bytes = None
    attempts: list[dict[str, Any]] = []
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True,
                                     headers={"User-Agent": "NivoFusion-Pyrenees/1.0 (public Aragon avalanche bulletin)"}) as client:
            for language, source_url in SOURCE_URLS:
                stage = "http_request"
                response = await client.get(source_url)
                stage = "http_status"
                try:
                    response.raise_for_status()
                except httpx.HTTPStatusError as exc:
                    if exc.response.status_code == 404:
                        attempts.append({"language": language, "source_url": source_url, "http_status": 404})
                        continue
                    raise
                stage = "response_content"
                content = response.content
                content_bytes = len(content)
                if content_bytes > MAX_XML_BYTES:
                    raise ValueError("aragon_caaml_payload_size_invalid")
                stage = "response_headers"
                headers = getattr(response, "headers", {})
                content_type = headers.get("content-type", "") if hasattr(headers, "get") else None
                stage = "caaml_parse"
                payload = parse_aragon_avalanche_caaml(
                    content, fallback_encoding=_content_type_charset(content_type),
                    source_url=source_url,
                )
                stage = "response_metadata"
                payload["http_status"] = response.status_code
                payload["source_language"] = language
                payload["failed_language_attempts"] = attempts
                payload["source_homepage"] = SOURCE_HOME_URL
                payload["license_reference"] = LEGAL_URL
                payload["commercial_reuse_authorized"] = written_permission
                payload["commercial_reuse_status"] = (
                    "AUTHORIZED_BY_WRITTEN_PERMISSION" if written_permission else "NOT_AUTHORIZED"
                )
                payload["runtime_mode"] = "COMMERCIAL" if commercial_mode else "NONCOMMERCIAL_PROTOTYPE"
                return payload
        if attempts:
            return {
                "source": SOURCE_ID, "source_url": SOURCE_URL,
                "source_homepage": SOURCE_HOME_URL, "license_reference": LEGAL_URL,
                "format": "CAAML_XML", "fetched_at": datetime.now(timezone.utc).isoformat(),
                "status": "UNAVAILABLE", "error_code": "SOURCE_HTTP_404", "http_status": 404,
                "failed_language_attempts": attempts, "scope": "REGIONAL_ARAGON_AVALANCHE_BULLETIN",
                "bulletins": [],
                "limitations": ["all official latest-language CAAML URLs returned HTTP 404; no fallback values are synthesized"],
            }
    except (httpx.HTTPError, UnicodeError, ValueError) as exc:
        error_code, http_status = _source_error_code(exc)
        diagnostics: dict[str, Any] = {
            "error_stage": stage,
            "error_type": type(exc).__name__,
        }
        if content_type is not None:
            diagnostics["response_content_type"] = str(content_type)[:160]
        if content_bytes is not None:
            diagnostics["response_content_bytes"] = content_bytes
        if isinstance(exc, UnicodeDecodeError):
            diagnostics["encoding_diagnostic"] = {
                "encoding": exc.encoding,
                "reason": exc.reason,
                "start": exc.start,
                "end": exc.end,
            }
        return {
            "source": SOURCE_ID,
            "source_url": SOURCE_URL,
            "source_homepage": SOURCE_HOME_URL,
            "license_reference": LEGAL_URL,
            "format": "CAAML_XML",
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "status": "UNAVAILABLE",
            "error_code": error_code,
            "http_status": http_status,
            **diagnostics,
            "scope": "REGIONAL_ARAGON_AVALANCHE_BULLETIN",
            "bulletins": [],
            "limitations": ["official bulletin fetch or CAAML parsing failed; no fallback values are synthesized"],
        }


@router.get("/api/v1/avalanche/aragon")
async def get_aragon_avalanche_bulletin():
    return await fetch_aragon_avalanche_bulletin()
