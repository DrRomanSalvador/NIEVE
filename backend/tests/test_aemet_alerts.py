from datetime import datetime, timezone

import pytest

from app.aemet_alerts import discover_pirineo_oscense_feed, parse_cap_message


def test_discover_pirineo_oscense_atom_feed_from_aemet_index():
    html = """
    <table>
      <tr><td>Huesca</td><td><a href="/avisos/huesca-rss.xml">RSS</a>
      <a href="/avisos/huesca-atom.xml">Atom</a></td></tr>
      <tr><td>Pirineo oscense</td><td><a href="/avisos/pirineo-rss.xml">RSS</a>
      <a href="/avisos/pirineo-atom.xml">Atom</a></td></tr>
    </table>
    """
    assert discover_pirineo_oscense_feed(html).endswith("/avisos/pirineo-atom.xml")


def test_parse_cap_only_returns_active_huesca_alerts():
    xml = """<?xml version="1.0" encoding="UTF-8"?>
    <alert xmlns="urn:oasis:names:tc:emergency:cap:1.2">
      <identifier>test-1</identifier><sender>http://www.aemet.es</sender>
      <sent>2026-12-19T10:00:00+00:00</sent><status>Actual</status><msgType>Alert</msgType>
      <info><event>Aviso de nevadas</event><headline>Nevadas en el Pirineo oscense</headline>
        <severity>Severe</severity><urgency>Immediate</urgency><certainty>Likely</certainty>
        <effective>2026-12-19T10:00:00+00:00</effective>
        <expires>2026-12-20T10:00:00+00:00</expires>
        <area><areaDesc>Pirineo oscense</areaDesc></area>
      </info>
    </alert>"""
    result = parse_cap_message(
        xml, now=datetime(2026, 12, 19, 11, tzinfo=timezone.utc)
    )
    assert result["status"] == "AVAILABLE"
    assert result["alerts"][0]["active"] is True
    assert result["alerts"][0]["severity"] == "Severe"


def test_cap_nonregional_or_expired_alert_is_not_active():
    xml = """<alert xmlns="urn:oasis:names:tc:emergency:cap:1.2">
      <identifier>test-2</identifier><status>Actual</status><msgType>Alert</msgType>
      <info><event>Rain</event><severity>Moderate</severity>
        <expires>2026-12-18T10:00:00+00:00</expires>
        <area><areaDesc>Teruel</areaDesc></area></info></alert>"""
    result = parse_cap_message(
        xml, now=datetime(2026, 12, 19, 11, tzinfo=timezone.utc)
    )
    assert result["alerts"] == []


def test_aemet_alert_index_rejects_non_aemet_feed_hosts():
    html = '<table><tr><td>Pirineo oscense</td><td><a href="https://evil.example/atom.xml">Atom</a></td></tr></table>'
    with pytest.raises(ValueError):
        discover_pirineo_oscense_feed(html)
