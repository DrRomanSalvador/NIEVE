#!/usr/bin/env python3
"""Fail closed on destructive SQL in the legacy schema and additive migrations."""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_PATTERNS = (
    (re.compile(r"\bDROP\s+(?:TABLE|SCHEMA|INDEX|DATABASE|TYPE|SEQUENCE|VIEW|MATERIALIZED\s+VIEW)\b", re.I), "DROP is forbidden"),
    (re.compile(r"\bTRUNCATE\b", re.I), "TRUNCATE is forbidden"),
    (re.compile(r"\bALTER\s+(?:TABLE|TYPE|INDEX|SCHEMA)\b[\s\S]*?\bDROP\b", re.I), "ALTER ... DROP is forbidden"),
)


def _strip_comments(sql: str) -> str:
    sql = re.sub(r"/\*[\s\S]*?\*/", "", sql)
    return re.sub(r"(?m)^\s*--.*$", "", sql)


def lint_sql_text(sql: str, source: str, *, migration: bool = False) -> list[str]:
    clean = _strip_comments(sql)
    errors = []
    for pattern, message in FORBIDDEN_PATTERNS:
        if pattern.search(clean):
            errors.append(f"{source}: {message}")
    statements = [item.strip() for item in clean.split(";") if item.strip()]
    for statement in statements:
        if re.match(r"\s*DELETE\s+FROM\b", statement, re.I) and not re.search(r"\bWHERE\b", statement, re.I):
            errors.append(f"{source}: DELETE without WHERE is forbidden")
        if migration and not re.match(
            r"\s*CREATE\s+(?:TABLE|INDEX)\s+IF\s+NOT\s+EXISTS\b",
            statement, re.I,
        ):
            errors.append(
                f"{source}: migration statement is not allowlisted additive DDL: "
                f"{' '.join(statement.split())[:100]}"
            )
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lint database/init.sql and versioned migrations")
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    root = args.root.resolve()
    targets = [(root / "database" / "init.sql", False)]
    targets.extend((path, True) for path in sorted((root / "database" / "migrations").glob("*.sql")))
    errors = []
    for path, is_migration in targets:
        if not path.is_file():
            errors.append(f"{path}: required SQL file is missing")
            continue
        errors.extend(lint_sql_text(path.read_text(encoding="utf-8"), str(path.relative_to(root)), migration=is_migration))
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"SQL safety lint passed: {len(targets)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
