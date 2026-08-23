from pathlib import Path

from khw.store.db import Database
from khw.store.queries import table_counts


def test_duckdb_migrations_are_idempotent(tmp_path: Path) -> None:
    path = tmp_path / "store.duckdb"
    with Database(path) as first:
        assert first.connection is not None
        assert table_counts(first.connection) == [
            ("facts", 0),
            ("needs", 0),
            ("surpluses", 0),
            ("shocks", 0),
        ]
    with Database(path) as second:
        assert second.connection is not None
        assert table_counts(second.connection) == [
            ("facts", 0),
            ("needs", 0),
            ("surpluses", 0),
            ("shocks", 0),
        ]
