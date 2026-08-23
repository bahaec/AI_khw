from pathlib import Path


def test_environment_access_is_centralized() -> None:
    root = Path(__file__).parents[2] / "src"
    for path in root.rglob("*.py"):
        if path.name == "config.py":
            continue
        assert "os.getenv" not in path.read_text(encoding="utf-8"), path
