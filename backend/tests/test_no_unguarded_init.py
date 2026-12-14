"""Static AST guard for lazy schema initialization and seed operations."""
from __future__ import annotations

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app"
DB_FILE = APP / "db.py"
MIGRATE_FILE = APP / "migrate.py"

ALLOWED_INITIALIZER_CALLERS = {
    "persist_weather_snapshot",
    "persist_predictions",
    "persist_normalized_observations",  # Dedicated, fail-closed idempotent source-observation writer.
    "persist_normalized_observations",  # Dedicated, fail-closed idempotent source-observation writer.
    "normalized_observation_status",
    "get_piste_geospatial",
    "geospatial_integrity_status",
}
INITIALIZATION_SQL = re.compile(
    r"^\s*(?:CREATE\s+(?:EXTENSION|TABLE|INDEX|UNIQUE\s+INDEX|SCHEMA|TYPE|SEQUENCE|TRIGGER|FUNCTION|VIEW)|"
    r"ALTER\s+(?:TABLE|SCHEMA|TYPE|SEQUENCE)|DROP\s+(?:TABLE|INDEX|EXTENSION|SCHEMA|TYPE|SEQUENCE)|"
    r"TRUNCATE\b|INSERT\s+INTO\s+(?:resort|piste)\b|UPDATE\s+(?:resort|piste)\b|"
    r"DELETE\s+FROM\s+(?:resort|piste)\b|MERGE\s+INTO\s+(?:resort|piste)\b|"
    r"COPY\s+(?:resort|piste)\b)",
    re.IGNORECASE,
)
FILE_READ_METHODS = {"open", "read_text", "read_bytes", "read"}


def _parents(tree: ast.AST) -> dict[ast.AST, ast.AST]:
    return {child: parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}


def _enclosing_function(node: ast.AST, parents: dict[ast.AST, ast.AST]) -> str | None:
    current = node
    while current in parents:
        current = parents[current]
        if isinstance(current, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return current.name
    return None


def _is_name(node: ast.AST, name: str) -> bool:
    return isinstance(node, ast.Name) and node.id == name


def _is_initializer_guard(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.If)
        and isinstance(node.test, ast.UnaryOp)
        and isinstance(node.test.op, ast.Not)
        and _is_name(node.test.operand, "_PERSISTENCE_AUTO_INIT")
    )


def _call_name(node: ast.Call) -> str | None:
    if isinstance(node.func, ast.Name):
        return node.func.id
    if isinstance(node.func, ast.Attribute):
        return node.func.attr
    return None


def _contains_init_sql_reference(node: ast.AST) -> bool:
    for child in ast.walk(node):
        if isinstance(child, ast.Name) and child.id in {"_SCHEMA_PATH", "SCHEMA_PATH", "INIT_SQL_PATH"}:
            return True
        if isinstance(child, ast.Constant) and isinstance(child.value, str):
            if "init.sql" in child.value.lower():
                return True
    return False


def test_initialize_locked_has_fail_closed_auto_init_guard_before_schema_work():
    tree = ast.parse(DB_FILE.read_text(encoding="utf-8"), filename=str(DB_FILE))
    initializer = next(
        node for node in tree.body
        if isinstance(node, ast.AsyncFunctionDef) and node.name == "_initialize_locked"
    )
    guards = [node for node in initializer.body if _is_initializer_guard(node)]
    assert len(guards) == 1, "_initialize_locked must have exactly one 'if not _PERSISTENCE_AUTO_INIT' guard"
    guard = guards[0]
    assert any(
        isinstance(node, ast.Return)
        and isinstance(node.value, ast.Constant)
        and node.value.value is False
        for node in ast.walk(guard)
    ), "auto-init-disabled branch must return False"
    guarded_line = guard.lineno

    init_sql_lines = []
    for node in ast.walk(initializer):
        if isinstance(node, ast.Call):
            if _contains_init_sql_reference(node):
                init_sql_lines.append(node.lineno)
            if _call_name(node) == "execute" and node.args:
                arg = node.args[0]
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                    if INITIALIZATION_SQL.search(arg.value):
                        init_sql_lines.append(node.lineno)
    assert init_sql_lines, "expected schema loading or initialization SQL in _initialize_locked"
    assert guarded_line < min(init_sql_lines), "schema loading/DDL/seed DML must follow the auto-init guard"


def test_all_initializer_calls_are_confined_to_audited_persistence_helpers():
    callsites = set()
    for path in APP.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        parents = _parents(tree)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            if not (isinstance(node.func, ast.Name) and node.func.id == "_initialize_locked"):
                continue
            assert path == DB_FILE, f"new _initialize_locked call outside db.py: {path}:{node.lineno}"
            caller = _enclosing_function(node, parents)
            assert caller in ALLOWED_INITIALIZER_CALLERS, (
                f"unaudited _initialize_locked call in {path}:{node.lineno} caller={caller}"
            )
            callsites.add(caller)
    assert callsites == ALLOWED_INITIALIZER_CALLERS, (
        f"initializer call-site inventory changed: expected {sorted(ALLOWED_INITIALIZER_CALLERS)}, "
        f"found {sorted(callsites)}"
    )


def test_init_sql_loading_and_initialization_ddl_are_confined_to_initializer_or_migrate():
    for path in APP.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        parents = _parents(tree)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                if _call_name(node) in FILE_READ_METHODS and _contains_init_sql_reference(node):
                    caller = _enclosing_function(node, parents)
                    assert (
                        path == DB_FILE and caller == "_initialize_locked"
                    ) or path == MIGRATE_FILE, (
                        f"init.sql file read outside guarded initializer/migration runner: {path}:{node.lineno}"
                    )
                if _contains_init_sql_reference(node):
                    caller = _enclosing_function(node, parents)
                    assert (
                        path == DB_FILE and caller == "_initialize_locked"
                    ) or path == MIGRATE_FILE, (
                        f"init.sql reference outside guarded initializer/migration runner: {path}:{node.lineno}"
                    )
                if _call_name(node) == "executescript":
                    assert path == MIGRATE_FILE, (
                        f"executescript outside migration runner: {path}:{node.lineno}"
                    )
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if INITIALIZATION_SQL.search(node.value):
                    caller = _enclosing_function(node, parents)
                    assert path == MIGRATE_FILE or (
                        path == DB_FILE and caller == "_initialize_locked"
                    ), f"initialization SQL outside initializer/migrate: {path}:{node.lineno}"
