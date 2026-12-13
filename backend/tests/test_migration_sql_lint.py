from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = spec_from_file_location("lint_migrations", ROOT / "scripts" / "lint_migrations.py")
MODULE = module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)
lint_sql_text = MODULE.lint_sql_text


def test_additive_idempotent_sql_passes():
    assert lint_sql_text("CREATE TABLE IF NOT EXISTS sample (id integer); ALTER TABLE sample ADD COLUMN IF NOT EXISTS name text;") == []


def test_drop_and_truncate_are_rejected():
    assert any("DROP" in item for item in lint_sql_text("DROP TABLE sample;"))
    assert any("TRUNCATE" in item for item in lint_sql_text("TRUNCATE TABLE sample;"))


def test_delete_requires_where():
    assert any("WHERE" in item for item in lint_sql_text("DELETE FROM sample;"))
    assert lint_sql_text("DELETE FROM sample WHERE id = 1;") == []


def test_alter_drop_is_rejected():
    assert any("DROP" in item for item in lint_sql_text("ALTER TABLE sample DROP COLUMN name;"))
