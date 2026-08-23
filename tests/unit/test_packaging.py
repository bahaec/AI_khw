import re
from importlib import resources
from pathlib import Path


def test_identity_data_is_readable_from_installed_package() -> None:
    for filename in ("countries.tsv", "aliases.tsv", "admin1.tsv", "source_ids.txt"):
        resource = resources.files("khw.data").joinpath(filename)
        assert resource.is_file(), f"missing packaged identity data: {filename}"
        assert resource.read_text(encoding="utf-8").strip(), f"empty identity data: {filename}"


def test_packaged_source_registry_matches_human_source_catalogue() -> None:
    resource = resources.files("khw.data").joinpath("source_ids.txt")
    registry = {
        line.strip()
        for line in resource.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    }
    docs = Path(__file__).parents[2] / "docs" / "data_sources.md"
    documented = set(
        re.findall(
            r"^source_id:\s*([a-z0-9_-]+)\s*$",
            docs.read_text(encoding="utf-8"),
            re.MULTILINE,
        )
    )
    assert registry == documented
