from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import refresh_aemet_alerts as aemet


def cap_xml(*, area="Pirineo oscense", code="622201", msg_type="Alert", expires=None):
    now = datetime(2026, 12, 22, 12, tzinfo=timezone.utc)
    expiry = expires or (now + timedelta(hours=8)).isoformat().replace("+00:00", "Z")
    root = ET.Element("{urn:oasis:names:tc:emergency:cap:1.2}alert")
    for name, value in (("identifier", "aemet-test-1"), ("sender", "http://www.aemet.es"), ("sent", "2026-12-22T11:00:00Z"), ("status", "Actual"), ("msgType", msg_type), ("scope", "Public")):
        ET.SubElement(root, f"{{urn:oasis:names:tc:emergency:cap:1.2}}{name}").text = value
    info = ET.SubElement(root, "{urn:oasis:names:tc:emergency:cap:1.2}info")
    for name, value in (("language", "es-ES"), ("event", "Aviso de nevadas"), ("headline", "Aviso amarillo por nevadas"), ("description", "Texto de prueba"), ("urgency", "Future"), ("severity", "Moderate"), ("certainty", "Likely"), ("effective", "2026-12-22T12:00:00Z"), ("onset", "2026-12-22T14:00:00Z"), ("expires", expiry)):
        ET.SubElement(info, f"{{urn:oasis:names:tc:emergency:cap:1.2}}{name}").text = value
    area_node = ET.SubElement(info, "{urn:oasis:names:tc:emergency:cap:1.2}area")
    ET.SubElement(area_node, "{urn:oasis:names:tc:emergency:cap:1.2}areaDesc").text = area
    geo = ET.SubElement(area_node, "{urn:oasis:names:tc:emergency:cap:1.2}geocode")
    ET.SubElement(geo, "{urn:oasis:names:tc:emergency:cap:1.2}valueName").text = "AEMET-Meteoalerta zona"
    ET.SubElement(geo, "{urn:oasis:names:tc:emergency:cap:1.2}value").text = code
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def rss_xml(title="Aviso. Nivel amarillo. Nevadas. Pirineo oscense", link="https://www.aemet.es/alert-test.xml"):
    root = ET.Element("rss", version="2.0")
    channel = ET.SubElement(root, "channel")
    item = ET.SubElement(channel, "item")
    ET.SubElement(item, "title").text = title
    ET.SubElement(item, "description").text = "AEMET warning"
    ET.SubElement(item, "link").text = link
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def test_builds_current_official_warning_for_exact_pirineo_oscense_zone():
    now = datetime(2026, 12, 22, 12, tzinfo=timezone.utc)
    payload = aemet.build_official_alerts(
        rss_xml(),
        lambda _url: cap_xml(),
        now,
    )
    assert payload["status"] == "AVAILABLE"
    assert payload["zone_code"] == "622201"
    assert payload["active_alert_count"] == 1
    assert payload["alerts"][0]["classification"] == "OFFICIAL_AEMET_WARNING"
    assert payload["alerts"][0]["severity"] == "Moderate"


def test_rejects_warning_from_another_zone_even_if_feed_title_matches():
    now = datetime(2026, 12, 22, 12, tzinfo=timezone.utc)
    payload = aemet.build_official_alerts(
        rss_xml(),
        lambda _url: cap_xml(area="Centro de Huesca", code="622202"),
        now,
    )
    assert payload["active_alert_count"] == 0


def test_expired_warning_is_not_published():
    now = datetime(2026, 12, 22, 12, tzinfo=timezone.utc)
    expired = (now - timedelta(minutes=1)).isoformat().replace("+00:00", "Z")
    payload = aemet.build_official_alerts(
        rss_xml(),
        lambda _url: cap_xml(expires=expired),
        now,
    )
    assert payload["active_alert_count"] == 0


def test_cancel_and_test_messages_are_not_published():
    now = datetime(2026, 12, 22, 12, tzinfo=timezone.utc)
    cancelled = aemet.parse_cap(cap_xml(msg_type="Cancel"), now)
    assert cancelled is None
    xml = cap_xml()
    root = ET.fromstring(xml)
    for node in root:
        if node.tag.endswith("status"):
            node.text = "Test"
    assert aemet.parse_cap(ET.tostring(root), now) is None


def test_feed_rejects_non_aemet_cap_link():
    now = datetime(2026, 12, 22, 12, tzinfo=timezone.utc)
    try:
        aemet.build_official_alerts(
            rss_xml(link="https://attacker.example/alert.xml"),
            lambda _url: cap_xml(),
            now,
        )
    except ValueError as exc:
        assert "HTTPS AEMET URL" in str(exc)
    else:
        raise AssertionError("non-AEMET URL must be rejected")


def test_feed_without_target_zone_is_valid_empty_state():
    now = datetime(2026, 12, 22, 12, tzinfo=timezone.utc)
    payload = aemet.build_official_alerts(
        rss_xml(title="Aviso. Nivel amarillo. Nevadas. Centro de Huesca"),
        lambda _url: (_ for _ in ()).throw(AssertionError("non-target CAP must not be fetched")),
        now,
    )
    assert payload["status"] == "AVAILABLE"
    assert payload["active_alert_count"] == 0
    assert "No active AEMET CAP warning" in payload["reason"]
