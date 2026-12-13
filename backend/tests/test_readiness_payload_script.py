import importlib.util
import json
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[2] / "scripts" / "check_readiness_payload.py"
SPEC = importlib.util.spec_from_file_location("check_readiness_payload", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def _payloads():
    persistence = {
        "state": "ready", "mode": "ready", "schema_ready": True,
        "missing_tables": [], "postgis_version": "3.7.0", "auto_init": False,
    }
    return (
        {"persistence": dict(persistence)},
        {"persistence": dict(persistence)},
        {"status": "ready", "persistence": dict(persistence)},
    )


def test_readiness_payload_script_accepts_coherent_contract(tmp_path, monkeypatch, capsys):
    values = _payloads()
    files = []
    for index, value in enumerate(values):
        path = tmp_path / f"{index}.json"
        path.write_text(json.dumps(value), encoding="utf-8")
        files.append(str(path))
    monkeypatch.setattr("sys.argv", ["check_readiness_payload.py", *files])
    assert MODULE.main() == 0
    assert "READINESS_COHERENCE=COHERENT" in capsys.readouterr().out


def test_readiness_payload_script_flags_missing_canonical_fields_informationally(tmp_path, monkeypatch, capsys):
    values = list(_payloads())
    values[0]["persistence"].pop("missing_tables")
    values[0]["persistence"].pop("postgis_version")
    files = []
    for index, value in enumerate(values):
        path = tmp_path / f"{index}.json"
        path.write_text(json.dumps(value), encoding="utf-8")
        files.append(str(path))
    monkeypatch.setattr("sys.argv", ["check_readiness_payload.py", *files])
    assert MODULE.main() == 0
    output = capsys.readouterr().out
    assert "missing canonical field missing_tables" in output
    assert "missing canonical field postgis_version" in output
