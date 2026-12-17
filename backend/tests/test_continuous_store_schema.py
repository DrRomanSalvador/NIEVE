import pytest

from app import continuous_store


class _Cursor:
    def __init__(self, value):
        self.value = value

    def fetchone(self):
        return (self.value,)


class _Connection:
    def __init__(self, table_name):
        self.table_name = table_name
        self.statements = []

    def execute(self, statement, params=None):
        self.statements.append(statement)
        return _Cursor(self.table_name)


def test_ensure_schema_only_checks_for_the_versioned_table():
    connection = _Connection("continuous_feed_snapshots")

    continuous_store._ensure_schema(connection)

    assert len(connection.statements) == 1
    assert "to_regclass('public.continuous_feed_snapshots')" in connection.statements[0]
    assert not any("CREATE " in statement.upper() for statement in connection.statements)


def test_ensure_schema_fails_closed_when_migration_is_missing():
    connection = _Connection(None)

    with pytest.raises(RuntimeError, match="continuous_feed_snapshots_schema_missing"):
        continuous_store._ensure_schema(connection)

    assert len(connection.statements) == 1
    assert not any("CREATE " in statement.upper() for statement in connection.statements)
