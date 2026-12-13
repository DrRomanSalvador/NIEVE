from pathlib import Path
import re


FRONTEND = Path(__file__).resolve().parents[2] / "frontend" / "app.js"


def test_catalog_failure_isolated_from_prediction_and_alert_failures():
    source = FRONTEND.read_text(encoding="utf-8")
    match = re.search(
        r"async function load\(\) \{(?P<body>[\s\S]*?)\n\}\n\$\(\"#refresh\"\)\.addEventListener",
        source,
    )
    assert match, "load() must remain present and discoverable"
    body = match.group("body")

    # The catalog request owns the only catch that reports catalog unavailability.
    catalog_catch = re.search(
        r"let catalog;(?P<try_block>[\s\S]*?)\n\n  state\.rows = catalog;",
        body,
    )
    assert catalog_catch, "catalog fetch must be isolated before prediction work"
    isolated = catalog_catch.group("try_block")
    assert "catch (error)" in isolated
    assert "state.rows = [];" in isolated
    assert "state.selected = null;" in isolated
    assert '$("#count").textContent = "—";' in isolated
    assert "No se pudo cargar el catálogo" in isolated

    # Prediction and alerts run only after the catalog try/catch has completed.
    after_catalog = body.split("state.rows = catalog;", 1)[1]
    assert "await selectPiste(selected, cycleId)" in after_catalog
    assert "await loadAlerts(resort, mode, cycleId)" in after_catalog
    assert "No se pudo cargar el catálogo" not in after_catalog
    assert "throw new Error(state.alertError" not in after_catalog
