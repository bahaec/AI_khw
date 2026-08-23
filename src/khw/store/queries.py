"""Named SQL queries used by the CLI and future pipeline stages."""

from typing import Any

import duckdb

COUNTS_SQL = """
SELECT table_name, row_count
FROM (
    SELECT 'facts' AS table_name, COUNT(*) AS row_count FROM facts
    UNION ALL SELECT 'needs', COUNT(*) FROM needs
    UNION ALL SELECT 'surpluses', COUNT(*) FROM surpluses
    UNION ALL SELECT 'shocks', COUNT(*) FROM shocks
)
ORDER BY CASE table_name
    WHEN 'facts' THEN 1 WHEN 'needs' THEN 2 WHEN 'surpluses' THEN 3 WHEN 'shocks' THEN 4 END
"""

FACTS_SQL = """
SELECT id, value, unit, confidence, source_id, as_of, method
FROM facts
ORDER BY id
"""

COUNTRY_STATUS_SQL = """
SELECT ? AS iso3, ? AS country_name, ? AS m49, ? AS aliases, ? AS identity_policy,
       'iso3166' AS identity_source, 'awaiting ingestion' AS ipc_status, 'N/A' AS ipc_age,
       'awaiting ingestion' AS faostat_status, 'N/A' AS faostat_age,
       'awaiting ingestion' AS fts_status, 'N/A' AS fts_age
"""


def table_counts(connection: duckdb.DuckDBPyConnection) -> list[tuple[str, int]]:
    return [(str(name), int(count)) for name, count in connection.execute(COUNTS_SQL).fetchall()]


def fact_rows(connection: duckdb.DuckDBPyConnection) -> list[tuple[Any, ...]]:
    return connection.execute(FACTS_SQL).fetchall()


def country_status(
    connection: duckdb.DuckDBPyConnection,
    iso3: str,
    name: str,
    m49: int,
    aliases: str,
    identity_policy: str,
) -> tuple[Any, ...]:
    return (
        connection.execute(
            COUNTRY_STATUS_SQL, [iso3, name, m49, aliases, identity_policy]
        ).fetchone()
        or ()
    )
