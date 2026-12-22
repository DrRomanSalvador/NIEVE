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


def _cap_xml(*, effective, onset=None, expires="2026-12-20T10:00:00+00:00", sent="2026-12-19T10:00:00+00:00"):
    onset_xml = f"<onset>{onset}</onset>" if onset else ""
    expires_xml = f"<expires>{expires}</expires>" if expires else ""
    return f"""<alert xmlns="urn:oasis:names:tc:emergency:cap:1.2">
      <identifier>temporal-test</identifier><sender>http://www.aemet.es</sender>
      <sent>{sent}</sent><status>Actual</status><msgType>Alert</msgType>
      <info><event>Snow</event><effective>{effective}</effective>{onset_xml}{expires_xml}
        <area><areaDesc>Pirineo oscense</areaDesc></area></info>
    </alert>"""


def test_cap_future_effective_time_is_scheduled_not_active():
    result = parse_cap_message(
        _cap_xml(effective="2026-12-19T12:00:00+00:00"),
        now=datetime(2026, 12, 19, 11, tzinfo=timezone.utc),
    )
    alert = result["alerts"][0]
    assert alert["temporal_status"] == "SCHEDULED"
    assert alert["active"] is False


def test_cap_future_onset_is_scheduled_even_when_effective_time_has_started():
    result = parse_cap_message(
        _cap_xml(
            effective="2026-12-19T10:00:00+00:00",
            onset="2026-12-19T13:00:00+00:00",
        ),
        now=datetime(2026, 12, 19, 11, tzinfo=timezone.utc),
    )
    alert = result["alerts"][0]
    assert alert["temporal_status"] == "SCHEDULED"
    assert alert["active"] is False


def test_cap_naive_expiry_is_unknown_not_active():
    result = parse_cap_message(
        _cap_xml(
            effective="2026-12-19T10:00:00+00:00",
            expires="2026-12-20T10:00:00",
        ),
        now=datetime(2026, 12, 19, 11, tzinfo=timezone.utc),
    )
    alert = result["alerts"][0]
    assert alert["temporal_status"] == "UNKNOWN"
    assert alert["active"] is False


def test_cap_expired_alert_is_marked_expired():
    result = parse_cap_message(
        _cap_xml(
            effective="2026-12-19T10:00:00+00:00",
            expires="2026-12-19T10:30:00+00:00",
        ),
        now=datetime(2026, 12, 19, 11, tzinfo=timezone.utc),
    )
    alert = result["alerts"][0]
    assert alert["temporal_status"] == "EXPIRED"
    assert alert["active"] is False


def test_cap_cancel_without_info_preserves_references_for_cancellation():
    xml = """<alert xmlns="urn:oasis:names:tc:emergency:cap:1.2">
      <identifier>cancel-1</identifier><sender>http://www.aemet.es</sender>
      <sent>2026-12-19T12:00:00+00:00</sent><status>Actual</status><msgType>Cancel</msgType>
      <references>http://www.aemet.es,old-alert,2026-12-19T10:00:00+00:00</references>
    </alert>"""
    result = parse_cap_message(
        xml, now=datetime(2026, 12, 19, 12, tzinfo=timezone.utc)
    )
    assert len(result["alerts"]) == 1
    message = result["alerts"][0]
    assert message["message_type"] == "Cancel"
    assert message["references"] == ["old-alert"]
    assert message["temporal_status"] == "CANCELLED"
    assert message["active"] is False


def test_cap_update_without_info_preserves_references_for_replacement():
    xml = """<alert xmlns="urn:oasis:names:tc:emergency:cap:1.2">
      <identifier>update-1</identifier><sender>http://www.aemet.es</sender>
      <sent>2026-12-19T12:00:00+00:00</sent><status>Actual</status><msgType>Update</msgType>
      <references>http://www.aemet.es,old-alert,2026-12-19T10:00:00+00:00</references>
    </alert>"""
    result = parse_cap_message(
        xml, now=datetime(2026, 12, 19, 12, tzinfo=timezone.utc)
    )
    assert len(result["alerts"]) == 1
    message = result["alerts"][0]
    assert message["message_type"] == "Update"
    assert message["references"] == ["old-alert"]
    assert message["active"] is False



def test_cap_cancel_with_nonregional_info_still_clears_referenced_regional_alert():
    xml = """<alert xmlns="urn:oasis:names:tc:emergency:cap:1.2">
      <identifier>cancel-2</identifier><sender>http://www.aemet.es</sender>
      <sent>2026-12-19T12:00:00+00:00</sent><status>Actual</status><msgType>Cancel</msgType>
      <references>http://www.aemet.es,old-regional-alert,2026-12-19T10:00:00+00:00</references>
      <info><event>Cancelación</event><area><areaDesc>Teruel</areaDesc></area></info>
    </alert>"""
    result = parse_cap_message(
        xml, now=datetime(2026, 12, 19, 12, tzinfo=timezone.utc)
    )
    assert len(result["alerts"]) == 1
    message = result["alerts"][0]
    assert message["message_type"] == "Cancel"
    assert message["references"] == ["old-regional-alert"]
    assert message["areas"] == []
    assert message["active"] is False
