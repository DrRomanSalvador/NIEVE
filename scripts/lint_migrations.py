#!/usr/bin/env python3
"""Reject destructive SQL in the canonical schema and versioned migrations."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SQL_PATHS = [ROOT / "database" / "init.sql", *sorted((ROOT / "database" / "migrations").glob("*.sql"))]


def strip_comments(sql: str) -> str:
    sql = re.sub(r"/\*.*?\*/", " ", sql, flags=re.S)
    return re.sub(r"--[^\n]*", " ", sql)


def lint_sql_text(sql: str) -> list[str]:
    errors = []
    for index, statement in enumerate(strip_comments(sql).split(";"), start=1):
        normalized = statement.strip()
        if not normalized:
            continue
        upper = normalized.upper()
        if re.search(r"\bDROP\b", upper):
            errors.append(f"statement {index}: DROP is prohibited")
        if re.search(r"\bTRUNCATE\b", upper):
            errors.append(f"statement {index}: TRUNCATE is prohibited")
        if re.search(r"\bDELETE\s+FROM\b", upper) and not re.search(r"\bWHERE\b", upper):
            errors.append(f"statement {index}: DELETE requires a WHERE clause")
        if re.search(r"\bALTER\b[\s\S]*?\bDROP\b", upper):
            errors.append(f"statement {index}: ALTER ... DROP is prohibited")
    return errors


def main() -> int:
    failed = False
    for path in SQL_PATHS:
        errors = lint_sql_text(path.read_text(encoding="utf-8"))
        if errors:
            failed = True
            for error in errors:
                print(f"{path.relative_to(ROOT)}: {error}")
        else:
            print(f"{path.relative_to(ROOT)}: SQL_ADDITIVE_LINT_OK")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
