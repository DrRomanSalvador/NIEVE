"""Official AEMET CAP alert feed for the Aragonese Pyrenees.

The feed URL is discovered from AEMET's official Aragón RSS/Atom index unless
AEMET_ALERTS_FEED_URL explicitly pins a reviewed feed. Alerts remain regional;
they are never converted into piste-specific danger ratings.
"""
from __future__ import annotations

import asyncio
import copy
import io
import os
import tarfile
import time
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse
from xml.etree import ElementTree as ET

import httpx
from fastapi import APIRouter

SOURCE_ID = "AEMET_METEOALERTA_CAP"
INDEX_URL = "https://www.aemet.es/es/rss_info/avisos/arn"
TIMEOUT = httpx.Timeout(12.0, connect=5.0)
MAX_BYTES = 2 * 1024 * 1024
CACHE_TTL_SECONDS = 120
ALLOWED_HOSTS = {"www.aemet.es", "aemet.es"}
router = APIRouter(tags=["official-alerts"])
_cache: dict = {"expires": 0.0, "value": None}
_lock = asyncio.Lock()


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].split(":")[-1]


class _AlertIndexParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: list[dict] = []
        self._row: dict | None = None
        self._anchor: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        attrs = dict(attrs)
        if tag == "tr":
            self._row = {"text": [], "links": []}
        elif tag == "a" and self._row is not None:
            self._anchor = []
            href = attrs.get("href")
            if href:
                self._row["links"].append({"href": href, "text": self._anchor})
        elif tag == "img" and self._anchor is not None and attrs.get("alt"):
            self._anchor.append(attrs["alt"])

    def handle_data(self, data):
        if self._row is not None and data.strip():
            self._row["text"].append(data.strip())
        if self._anchor is not None and data.strip():
            self._anchor.append(data.strip())

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag == "a":
            self._anchor = None
        elif tag == "tr" and self._row is not None:
            self.rows.append(self._row)
            self._row = None


def discover_pirineo_oscense_feed(index_html: str, *, base_url: str = INDEX_URL) -> str:
    parser = _AlertIndexParser()
    parser.feed(index_html)
    candidates = []
    for row in parser.rows:
        label = " ".join(row["text"]).casefold()
        if "pirineo oscense" not in label and "huesca" not in label:
            continue
        region_score = 4 if "pirineo oscense" in label else 1
        for link in row["links"]:
            href = urljoin(base_url, link["href"])
            parsed = urlparse(href)
            if parsed.scheme == "http" and parsed.hostname in ALLOWED_HOSTS:
                href = "https://" + parsed.netloc + parsed.path + (("?" + parsed.query) if parsed.query else "")
                parsed = urlparse(href)
            if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
                continue
            anchor_text = " ".join(link["text"]).casefold()
            href_text = (parsed.path + "?" + parsed.query).casefold()
            is_feed = parsed.path.lower().endswith(".xml") or "atom" in href_text or "rss" in href_text
            if not is_feed:
                continue
            score = region_score
            if "atom" in anchor_text or "atom" in href_text:
                score += 4
            elif "rss" in anchor_text or "rss" in href_text:
                score += 2
            if parsed.path.lower().endswith(".xml"):
                score += 1
            candidates.append((score, href))
    if not candidates:
        raise ValueError("aemet_pirineo_oscense_feed_not_found_in_official_index")
    return sorted(candidates, reverse=True)[0][1]


def _child_text(node: ET.Element, name: str) -> str | None:
    for child in node.iter():
        if _local(child.tag) == name and child.text and child.text.strip():
            return child.text.strip()
    return None


def parse_cap_message(xml_text: str, *, now: datetime | None = None) -> dict:
    encoded = xml_text.encode("utf-8")
    if not encoded or len(encoded) > MAX_BYTES or "<!DOCTYPE" in xml_text.upper() or "<!ENTITY" in xml_text.upper():
        raise ValueError("aemet_cap_payload_invalid")
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise ValueError("aemet_cap_xml_invalid") from exc
    if _local(root.tag) != "alert":
        raise ValueError("aemet_cap_root_invalid")
    infos = [node for node in root if _local(node.tag) == "info"]
    records = []
    now = now or datetime.now(timezone.utc)
    references = []
    for value in [child.text for child in root if _local(child.tag) == "references" and child.text]:
        parts = [part.strip() for part in value.split(",")]
        references.extend(parts[index] for index in range(1, len(parts), 3) if index < len(parts))
    for info in infos:
        areas = [
            child.text.strip()
            for area in info.iter() if _local(area.tag) == "area"
            for child in area if _local(child.tag) == "areaDesc" and child.text and child.text.strip()
        ]
        area_text = " | ".join(areas)
        regional = any(term in area_text.casefold() for term in ("huesca", "pirineo oscense"))
        if not regional:
            continue
        expires = _child_text(info, "expires")
        effective = _child_text(info, "effective") or _child_text(root, "sent")
        onset = _child_text(info, "onset")

        def cap_time(value: str | None) -> datetime | None:
            if not value:
                return None
            try:
                parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            except ValueError:
                return None
            if parsed.tzinfo is None or parsed.utcoffset() is None:
                return None
            return parsed.astimezone(timezone.utc)

        effective_at = cap_time(effective)
        onset_at = cap_time(onset)
        expires_at = cap_time(expires)
        if effective_at is None or (onset is not None and onset_at is None) or (expires is not None and expires_at is None):
            temporal_status = "UNKNOWN"
        elif expires_at is not None and expires_at <= now.astimezone(timezone.utc):
            temporal_status = "EXPIRED"
        elif effective_at > now.astimezone(timezone.utc) or (onset_at is not None and onset_at > now.astimezone(timezone.utc)):
            temporal_status = "SCHEDULED"
        else:
            temporal_status = "ACTIVE"

        records.append({
            "identifier": _child_text(root, "identifier"),
            "references": references,
            "sender": _child_text(root, "sender"),
            "sent": _child_text(root, "sent"),
            "status": _child_text(root, "status"),
            "message_type": _child_text(root, "msgType"),
            "event": _child_text(info, "event"),
            "headline": _child_text(info, "headline"),
            "description": _child_text(info, "description"),
            "instruction": _child_text(info, "instruction"),
            "severity": _child_text(info, "severity"),
            "urgency": _child_text(info, "urgency"),
            "certainty": _child_text(info, "certainty"),
            "effective": effective,
            "onset": onset,
            "expires": expires,
            "temporal_status": temporal_status,
            "areas": areas,
            "active": temporal_status == "ACTIVE" and _child_text(root, "status") == "Actual"
                      and _child_text(root, "msgType") in {"Alert", "Update"},
        })
    message_type = _child_text(root, "msgType")
    if not records and message_type in {"Update", "Cancel"}:
        records.append({
            "identifier": _child_text(root, "identifier"),
            "references": references,
            "sender": _child_text(root, "sender"),
            "sent": _child_text(root, "sent"),
            "status": _child_text(root, "status"),
            "message_type": message_type,
            "temporal_status": "CANCELLED" if message_type == "Cancel" else "UNKNOWN",
            "areas": [],
            "active": False,
        })
    return {
        "source_id": SOURCE_ID,
        "format": "AEMET_CAP_1_2",
        "status": "AVAILABLE",
        "alerts": records,
    }


async def fetch_official_aemet_alerts(*, force_refresh: bool = False) -> dict:
    async with _lock:
        now_mono = time.monotonic()
        if not force_refresh and _cache["value"] is not None and now_mono < _cache["expires"]:
            result = copy.deepcopy(_cache["value"])
            result["served_from_cache"] = True
            return result
        try:
            async with httpx.AsyncClient(
                timeout=TIMEOUT, follow_redirects=True,
                headers={"User-Agent": "NivoFusion-Pyrenees/1.0 (AEMET official CAP alerts)"},
            ) as client:
                configured_feed = os.getenv("AEMET_ALERTS_FEED_URL", "").strip()
                if configured_feed:
                    feed_url = configured_feed
                    parsed = urlparse(feed_url)
                    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
                        raise ValueError("aemet_alert_feed_host_rejected")
                    index_url = INDEX_URL
                else:
                    index_response = await client.get(INDEX_URL)
                    index_response.raise_for_status()
                    if len(index_response.content) > MAX_BYTES:
                        raise ValueError("aemet_alert_index_oversized")
                    index_url = INDEX_URL
                    feed_url = discover_pirineo_oscense_feed(index_response.text)
                feed_response = await client.get(feed_url)
                feed_response.raise_for_status()
                if len(feed_response.content) > MAX_BYTES:
                    raise ValueError("aemet_alert_feed_oversized")
                try:
                    feed_root = ET.fromstring(feed_response.content)
                except ET.ParseError as exc:
                    raise ValueError("aemet_alert_feed_xml_invalid") from exc
                entries = [node for node in feed_root.iter() if _local(node.tag) in {"entry", "item"}]
                links = []
                for entry in entries[:50]:
                    href = next((
                        value for child in entry.iter() if _local(child.tag) == "link"
                        for key, value in child.attrib.items()
                        if _local(key) == "href" and value
                    ), None)
                    if href:
                        message_url = urljoin(feed_url, href)
                        parsed = urlparse(message_url)
                        if parsed.scheme == "https" and parsed.hostname in ALLOWED_HOSTS:
                            links.append(message_url)

                semaphore = asyncio.Semaphore(6)
                async def fetch_cap(url: str) -> tuple[list[dict], str | None]:
                    parsed_path = urlparse(url).path.lower()
                    try:
                        async with semaphore:
                            response = await client.get(url)
                            response.raise_for_status()
                        if parsed_path.endswith((".tar.gz", ".tgz")):
                            if len(response.content) > 10 * MAX_BYTES:
                                raise ValueError("aemet_cap_archive_oversized")
                            parsed_records = []
                            with tarfile.open(fileobj=io.BytesIO(response.content), mode="r:gz") as archive:
                                for member in archive.getmembers():
                                    if not member.isfile() or not member.name.lower().endswith(".xml"):
                                        continue
                                    if member.size <= 0 or member.size > MAX_BYTES:
                                        continue
                                    handle = archive.extractfile(member)
                                    if handle is None:
                                        continue
                                    parsed_records.extend(parse_cap_message(handle.read().decode("utf-8"))["alerts"])
                            return parsed_records, None
                        if not parsed_path.endswith(".xml"):
                            return [], None
                        if len(response.content) > MAX_BYTES:
                            raise ValueError("aemet_cap_payload_oversized")
                        return parse_cap_message(response.content.decode("utf-8"))["alerts"], None
                    except (httpx.HTTPError, UnicodeError, ValueError, tarfile.TarError) as exc:
                        return [], type(exc).__name__

                fetched_messages = await asyncio.gather(*(fetch_cap(url) for url in links))
                alerts = []
                errors = []
                seen = set()
                for url, (records, error) in zip(links, fetched_messages):
                    if error:
                        errors.append(error)
                    for item in records:
                        key = item.get("identifier")
                        if key and key not in seen:
                            seen.add(key)
                            item["url"] = url
                            alerts.append(item)
            cancelled_or_replaced = {
                reference
                for item in alerts
                if item.get("message_type") in {"Update", "Cancel"}
                for reference in item.get("references", [])
            }
            active = [
                item for item in alerts
                if item.get("active") and item.get("identifier") not in cancelled_or_replaced
            ]
            scheduled = [
                item for item in alerts
                if item.get("temporal_status") == "SCHEDULED"
                and item.get("status") == "Actual"
                and item.get("message_type") in {"Alert", "Update"}
                and item.get("identifier") not in cancelled_or_replaced
            ]
            payload = {
                "source_id": SOURCE_ID,
                "source_owner": "Agencia Estatal de Meteorología",
                "status": "AVAILABLE" if not errors else ("DEGRADED" if alerts else "UNAVAILABLE"),
                "scope": "PIRINEO_OSCENSE_HUESCA",
                "format": "AEMET_CAP_1_2_ATOM",
                "index_url": index_url,
                "feed_url": feed_url,
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "active_count": len(active),
                "alerts": active,
                "scheduled_alerts": scheduled,
                "messages_seen": len(alerts),
                "message_errors": errors,
                "attribution": "Fuente: AEMET. Avisos oficiales de fenómenos meteorológicos adversos.",
                "limitations": [
                    "regional meteorological alerts; not piste-specific avalanche or operational alerts",
                    "CAP updates and cancellations must be interpreted by identifier and message type",
                    "feed absence or retrieval failure is not proof of no meteorological risk",
                ],
                "served_from_cache": False,
            }
            _cache.update({"expires": time.monotonic() + CACHE_TTL_SECONDS, "value": copy.deepcopy(payload)})
            return payload
        except (httpx.HTTPError, UnicodeError, ValueError) as exc:
            return {
                "source_id": SOURCE_ID,
                "source_owner": "Agencia Estatal de Meteorología",
                "status": "UNAVAILABLE",
                "scope": "PIRINEO_OSCENSE_HUESCA",
                "index_url": INDEX_URL,
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "active_count": None,
                "alerts": [],
                "error_code": str(exc) if str(exc).startswith("aemet_") else type(exc).__name__,
                "served_from_cache": False,
            }


@router.get("/api/v1/alerts/official")
async def official_aemet_alerts():
    return await fetch_official_aemet_alerts()
