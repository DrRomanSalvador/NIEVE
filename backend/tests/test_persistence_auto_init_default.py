"""The application must fail closed when no auto-init setting is supplied."""
import os
import subprocess
import sys
from pathlib import Path


def test_persistence_auto_init_defaults_false_in_clean_process():
    backend = Path(__file__).resolve().parents[1]
    env = os.environ.copy()
    env.pop("PERSISTENCE_AUTO_INIT", None)
    env.pop("DATABASE_URL", None)
    env["PYTHONPATH"] = str(backend)
    code = "import app.db; assert app.db._PERSISTENCE_AUTO_INIT is False"
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=backend,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
