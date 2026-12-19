from pathlib import Path
import re

import pytest

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"


def read(name: str) -> str:
    return (FRONTEND / name).read_text(encoding="utf-8")


def test_page_is_mobile_ready_and_self_contained():
    html = read("trust.html")
    assert 'name="viewport"' in html
    assert "/static/trust.css" in html
    assert "/static/trust.js" in html
    assert "Estado de datos" in html


def test_page_only_calls_the_data_trust_endpoint():
    js = read("trust.js")
    assert 'const ENDPOINT = "/api/ops/data-trust";' in js
    assert js.count("fetch(") == 1
    assert "fetch(ENDPOINT" in js


def test_page_never_renders_fallback_values_on_failure():
    js = read("trust.js")
    assert "HTTP ${response.status}" in js
    assert "No se muestran valores de ejemplo" in js
    assert "AUSENTE" in js


def test_verdict_labels_cover_backend_contract():
    try:
        from app.data_trust import VERDICTS as backend_verdicts
    except ImportError:
        pytest.skip("requiere PR #179 (app.data_trust) para comprobar el contrato")
    js = read("trust.js")
    match = re.search(r"const VERDICTS = \[(?P<body>[^\]]+)\]", js)
    assert match, "trust.js must declare VERDICTS"
    frontend_verdicts = re.findall(r'"([A-Z_]+)"', match.group("body"))
    assert frontend_verdicts == list(backend_verdicts)


def test_index_links_to_the_trust_dashboard():
    html = read("index.html")
    assert "/static/trust.html" in html


def test_dashboard_states_its_limits():
    html = read("trust.html")
    assert "No evalúa exactitud" in html
    assert "no un SLA acordado" in html


def test_download_controls_start_hidden_and_appear_only_after_success():
    html = read("trust.html")
    js = read("trust.js")
    assert 'id="download-csv" hidden' in html
    assert 'id="download-json" hidden' in html
    assert '$("download-csv").hidden = false;' in js
    assert '$("download-json").hidden = false;' in js


def test_failed_query_clears_payload_and_hides_download_controls():
    js = read("trust.js")
    error_handler = js.split("function showError(error) {", 1)[1].split("\n}\n", 1)[0]
    assert "state.payload = null;" in error_handler
    assert '$("download-csv").hidden = true;' in error_handler
    assert '$("download-json").hidden = true;' in error_handler
