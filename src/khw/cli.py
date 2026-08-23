"""The KHW command-line interface."""

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from khw.config import get_settings
from khw.ids import country_sources, resolve_country, supported_countries
from khw.store.db import Database
from khw.store.queries import country_status, fact_rows, table_counts

app = typer.Typer(help="Crisis diplomacy proposal engine")
inspect_app = typer.Typer(help="Inspect local store contents")
app.add_typer(inspect_app, name="inspect")
console = Console()


@inspect_app.callback(invoke_without_command=True)
def inspect(
    countries: Annotated[
        bool, typer.Option("--countries", help="List global country identity coverage")
    ] = False,
    db_path: Annotated[
        Path | None, typer.Option("--db-path", help="Override the configured DuckDB path")
    ] = None,
    iso3: Annotated[
        str | None,
        typer.Option("--iso3", help="Show full identity and source detail for one country"),
    ] = None,
) -> None:
    """Inspect the current store; empty tables are valid and explicitly labelled."""
    settings = get_settings()
    path = settings.resolved_db_path if db_path is None else db_path
    with Database(path) as database:
        if database.connection is None:
            raise RuntimeError("database connection was not opened")
        counts = table_counts(database.connection)
        table = Table(title=f"KHW store: {path}")
        table.add_column("Table")
        table.add_column("Rows", justify="right")
        for table_name, row_count in counts:
            table.add_row(table_name, str(row_count))
        console.print(table)

        facts = Table(title="Facts")
        for heading in ("ID", "Value", "Unit", "Confidence", "Source", "As of", "Method"):
            facts.add_column(heading)
        for row in fact_rows(database.connection):
            facts.add_row(*(str(value) for value in row))
        console.print(facts)

        if countries or iso3 is not None:
            console.print(
                "Identity is global; per-source data and age columns are awaiting ingestion."
            )
            identity_by_iso = {identity.iso3: identity for identity in country_sources()}
            country_by_iso = {country.iso3: country for country in supported_countries()}
            if iso3 is not None:
                canonical = resolve_country(iso3)
                if canonical is None:
                    raise typer.BadParameter("unknown or ambiguous ISO3, name, or alias")
                selected = [identity_by_iso[canonical]]
                detailed = True
            else:
                selected = list(identity_by_iso.values())
                detailed = False
            if detailed:
                detail_headings = (
                    "ISO3",
                    "Country",
                    "M49",
                    "Aliases",
                    "Identity policy",
                    "Identity source",
                    "IPC data",
                    "IPC age",
                    "FAOSTAT data",
                    "FAOSTAT age",
                    "FTS data",
                    "FTS age",
                )
                country_table = Table(title="Country identity and ingestion detail")
                country_table.add_column("Field", no_wrap=True)
                country_table.add_column("Value", overflow="fold")
            else:
                country_table = Table(title="Global identity coverage")
                country_table.add_column("ISO3", width=5, no_wrap=True)
                country_table.add_column("Country", width=30, no_wrap=True, overflow="ellipsis")
                country_table.add_column("M49", width=5, no_wrap=True)
                country_table.add_column("Identity source", width=11, no_wrap=True)
                country_table.add_column("Data status", width=20, no_wrap=True)
            for identity in selected:
                country = country_by_iso[identity.iso3]
                row = country_status(
                    database.connection,
                    identity.iso3,
                    identity.name,
                    identity.m49,
                    ", ".join(country.names[1:]),
                    identity.policy,
                )
                if detailed:
                    for heading, value in zip(detail_headings, row, strict=True):
                        country_table.add_row(heading, str(value))
                else:
                    country_table.add_row(
                        str(row[0]), str(row[1]), str(row[2]), str(row[5]), str(row[6])
                    )
            console.print(country_table)


if __name__ == "__main__":
    app()
