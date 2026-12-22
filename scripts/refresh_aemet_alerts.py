from __future__ import annotations

import argparse
import html
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

FEED_URL = "https://www.aemet.es/documentos_d/eltiempo/prediccion/avisos/rss/CAP_AFAE_wah_RSS.xml"
SOURCE_URL = "https://www.aemet.es/es/rss_info/avisos/arn"
CAP_ZONE_CODE = "622201"
CAP_ZONE_NAME = "Pirineo oscense"
MAX_FEED_BYTES = 2_000_000
MAX_CAP_BYTES = 1_000_000
MAX_MATCHING_ITEMS = 30
FRESHNESS_LIMIT_SECONDS = 15 * 60


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def stamp(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def child_text(node: ET.Element, name: str) -> str | None:
    for child in list(node):
        if local_name(child.tag) == name.lower():
            value = (child.text or "").strip()
            return value or None
    return None


def descendants(node: ET.Element, name: str) -> list[ET.Element]:
    return [item for item in node.iter() if local_name(item.tag) == name.lower()]


def parse_time(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            return None
        return parsed.astimezone(timezone.utc)
    except ValueError:
        return None


def safe_aemet_url(value: str) -> str:
    parsed = urlparse(value)
    if parsed.scheme != "https" or parsed.hostname not in {"www.aemet.es", "aemet.es"}:
        raise ValueError("CAP link is not an HTTPS AEMET URL")
    return value


def fetch_bytes(url: str, limit: int) -> bytes:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "NIEVE-MVP/1.0 (+https://github.com/aramonnieve/NIEVE/issues)", "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml"},
    )
    with urllib.request.urlopen(request, timeout=15) as response:
        if response.status != 200:
            raise RuntimeError(f"AEMET HTTP {response.status}")
        content = response.read(limit + 1)
    if not content or len(content) > limit:
        raise ValueError("AEMET response is empty or exceeds size limit")
    return content


def feed_items(feed_xml: bytes) -> list[tuple[str, str, str]]:
    root = ET.fromstring(feed_xml)
    if local_name(root.tag) not in {"rss", "feed"}:
        raise ValueError("AEMET feed root is not RSS or Atom")
    found = []
    for item in root.iter():
        if local_name(item.tag) not in {"item", "entry"}:
            continue
        title = child_text(item, "title") or ""
        description = child_text(item, "description") or child_text(item, "summary") or ""
        link = child_text(item, "link")
        if not link:
            for candidate in list(item):
                if local_name(candidate.tag) == "link":
                    link = candidate.attrib.get("href")
                    if link:
                        break
        if link:
            found.append((title, html.unescape(description), link.strip()))
    return found


def is_target_item(title: str, description: str) -> bool:
    text = re.sub(r"\s+", " ", f"{title} {description}").casefold()
    return CAP_ZONE_NAME.casefold() in text or CAP_ZONE_CODE in text


def parse_cap(cap_xml: bytes, now: datetime) -> dict | None:
    root = ET.fromstring(cap_xml)
    if local_name(root.tag) != "alert":
        raise ValueError("CAP document root is not alert")
    status = child_text(root, "status")
    scope = child_text(root, "scope")
    message_type = child_text(root, "msgtype")
    if status != "Actual" or scope != "Public" or message_type not in {"Alert", "Update"}:
        return None

    infos = descendants(root, "info")
    selected = next((x for x in infos if child_text(x, "language") in {"es-ES", "es"}), infos[0] if infos else None)
    if selected is None:
        return None

    matched_areas = []
    for area in descendants(selected, "area"):
        area_desc = child_text(area, "areadesc") or ""
        code_match = any(
            child_text(code, "valuename") in {"AEMET-Meteoalerta zona", "AEMET-Meteoalerta zona de aviso"}
            and child_text(code, "value") == CAP_ZONE_CODE
            for code in descendants(area, "geocode")
        )
        if code_match or area_desc.casefold() == CAP_ZONE_NAME.casefold():
            matched_areas.append(area_desc or CAP_ZONE_NAME)
    if not matched_areas:
        return None

    identifier = child_text(root, "identifier")
    sent = parse_time(child_text(root, "sent"))
    expires_raw = child_text(selected, "expires")
    expires = parse_time(expires_raw)
    if not identifier or not sent or not expires:
        raise ValueError("CAP alert lacks identifier, timezone-aware sent or expires timestamp")
    if expires <= now:
        return None

    parameters = []
    for parameter in descendants(selected, "parameter"):
        name = child_text(parameter, "valueName")
        value = child_text(parameter, "value")
        if name or value:
            parameters.append({"name": name, "value": value})

    return {
        "id": identifier,
        "message_type": message_type,
        "sent": stamp(sent),
        "effective": child_text(selected, "effective"),
        "onset": child_text(selected, "onset"),
        "expires": stamp(expires),
        "event": child_text(selected, "event"),
        "headline": child_text(selected, "headline"),
        "description": child_text(selected, "description"),
        "instruction": child_text(selected, "instruction"),
        "urgency": child_text(selected, "urgency"),
        "severity": child_text(selected, "severity"),
        "certainty": child_text(selected, "certainty"),
        "areas": sorted(set(matched_areas)),
        "parameters": parameters,
        "source_url": SOURCE_URL,
        "cap_zone_code": CAP_ZONE_CODE,
        "classification": "OFFICIAL_AEMET_WARNING",
    }


def build_official_alerts(feed_xml: bytes, fetch_cap, now: datetime) -> dict:
    entries = feed_items(feed_xml)
    candidates = [(title, description, link) for title, description, link in entries if is_target_item(title, description)]
    if len(candidates) > MAX_MATCHING_ITEMS:
        raise ValueError("AEMET target-zone item count exceeds safety limit")

    alerts = {}
    for _title, _description, raw_link in candidates:
        link = safe_aemet_url(raw_link)
        if not link.lower().split("?", 1)[0].endswith(".xml"):
            raise ValueError("AEMET target-zone feed item does not link to a CAP XML document")
        alert = parse_cap(fetch_cap(link), now)
        if alert:
            alerts[alert["id"]] = alert

    ordered = sorted(alerts.values(), key=lambda x: (x.get("onset") or "", x["sent"], x["id"]))
    return {
        "schema_version": "1.0",
        "source": "AEMET CAP 1.2 RSS",
        "source_url": SOURCE_URL,
        "feed_url": FEED_URL,
        "zone": CAP_ZONE_NAME,
        "zone_code": CAP_ZONE_CODE,
        "status": "AVAILABLE",
        "retrieved_at": stamp(now),
        "refresh_interval_seconds": 300,
        "freshness_limit_seconds": FRESHNESS_LIMIT_SECONDS,
        "active_alert_count": len(ordered),
        "alerts": ordered,
        "reason": None if ordered else "No active AEMET CAP warning for the Pirineo oscense zone in the retrieved feed.",
        "attribution": "AEMET (Agencia Estatal de Meteorología)",
        "licence_status": "AEMET permits reuse with attribution; verify current legal notice before commercial redistribution.",
    }


def refresh_contract(path: Path, now: datetime | None = None) -> dict:
    current = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(current, dict) or current.get("schema_version") != "1.0":
        raise ValueError("Existing alerts contract is invalid")
    current_time = now or utc_now()
    feed = fetch_bytes(FEED_URL, MAX_FEED_BYTES)
    payload = build_official_alerts(feed, lambda url: fetch_bytes(url, MAX_CAP_BYTES), current_time)
    current["official_alerts"] = payload
    path.write_text(json.dumps(current, ensure_ascii=False, allow_nan=False, indent=2) + "\n", encoding="utf-8")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--contract", type=Path, required=True)
    args = parser.parse_args()
    payload = refresh_contract(args.contract)
    print(json.dumps({key: value for key, value in payload.items() if key != "alerts"} | {"alerts": payload["active_alert_count"]}, ensure_ascii=False))
    if payload["status"] != "AVAILABLE":
        raise RuntimeError("AEMET warning feed not available")


if __name__ == "__main__":
    main()
