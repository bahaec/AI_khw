from pathlib import Path

from typer.testing import CliRunner

from khw.cli import app


def test_inspect_empty_store(tmp_path: Path) -> None:
    result = CliRunner().invoke(app, ["inspect", "--db-path", str(tmp_path / "empty.duckdb")])
    assert result.exit_code == 0, result.stdout
    assert "Facts" in result.stdout
    assert "ID" in result.stdout
    assert "Rows" in result.stdout


def test_inspect_countries_lists_global_identity(tmp_path: Path) -> None:
    result = CliRunner().invoke(
        app, ["inspect", "--countries", "--db-path", str(tmp_path / "empty.duckdb")]
    )
    assert result.exit_code == 0, result.stdout
    assert "Global identity and ingestion coverage" in result.stdout
    assert "awaiting ingestion" in result.stdout
    assert "TUR" in result.stdout
    assert "SYR" in result.stdout
