"""Single-file DuckDB store and idempotent schema migrations."""

from pathlib import Path
from typing import Any

import duckdb

MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        1,
        """
        CREATE TABLE IF NOT EXISTS migrations (
            version INTEGER PRIMARY KEY,
            applied_at TIMESTAMP NOT NULL
        );
        CREATE TABLE IF NOT EXISTS facts (
            id VARCHAR PRIMARY KEY,
            value DOUBLE NOT NULL,
            unit VARCHAR NOT NULL,
            confidence DOUBLE NOT NULL,
            source_id VARCHAR NOT NULL,
            source_url VARCHAR NOT NULL,
            as_of DATE NOT NULL,
            retrieved_at TIMESTAMP NOT NULL,
            method VARCHAR NOT NULL,
            notes VARCHAR
        );
        CREATE TABLE IF NOT EXISTS needs (
            id VARCHAR PRIMARY KEY,
            admin_area VARCHAR NOT NULL,
            resource VARCHAR NOT NULL,
            quantity_fact_id VARCHAR NOT NULL,
            period_start DATE NOT NULL,
            period_end DATE NOT NULL,
            severity INTEGER,
            people_affected_fact_id VARCHAR
        );
        CREATE TABLE IF NOT EXISTS surpluses (
            id VARCHAR PRIMARY KEY,
            country_iso3 VARCHAR NOT NULL,
            resource VARCHAR NOT NULL,
            quantity_fact_id VARCHAR NOT NULL,
            period_start DATE NOT NULL,
            period_end DATE NOT NULL,
            baseline_method VARCHAR NOT NULL
        );
        CREATE TABLE IF NOT EXISTS shocks (
            id VARCHAR PRIMARY KEY,
            kind VARCHAR NOT NULL,
            areas_json VARCHAR NOT NULL,
            started_at TIMESTAMP NOT NULL,
            severity_fact_id VARCHAR NOT NULL,
            exposed_population_fact_id VARCHAR
        );
        """,
    ),
)


class Database:
    """A context-managed DuckDB connection with migrations applied on open."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.connection: duckdb.DuckDBPyConnection | None = None

    def __enter__(self) -> "Database":
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = duckdb.connect(str(self.path))
        self.migrate()
        return self

    def __exit__(self, exc_type: Any, exc_value: Any, traceback: Any) -> None:
        if self.connection is not None:
            self.connection.close()
            self.connection = None

    def migrate(self) -> None:
        if self.connection is None:
            raise RuntimeError("Database must be opened as a context manager")
        for version, sql in MIGRATIONS:
            self.connection.execute(sql)
            current = self.connection.execute(
                "SELECT COUNT(*) FROM migrations WHERE version = ?", [version]
            ).fetchone()
            if current is not None and current[0] == 0:
                self.connection.execute(
                    "INSERT INTO migrations(version, applied_at) VALUES (?, current_timestamp)",
                    [version],
                )
