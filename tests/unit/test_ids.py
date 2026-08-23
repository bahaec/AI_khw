from khw.ids import resolve_admin1, resolve_country, supported_countries


def test_global_registry_is_present() -> None:
    assert len(supported_countries()) >= 195


def test_real_aliases_resolve_without_fuzzy_matching() -> None:
    aliases = {
        "Türkiye": "TUR",
        "Turkey": "TUR",
        "TUR": "TUR",
        "792": "TUR",
        "Republic of Türkiye": "TUR",
        "Syrian Arab Republic": "SYR",
        "Syria": "SYR",
        "SYR": "SYR",
        "760": "SYR",
        "United States of America": "USA",
        "US": "USA",
        "840": "USA",
        "United Kingdom": "GBR",
        "UK": "GBR",
        "Russia": "RUS",
        "Iran": "IRN",
        "South Korea": "KOR",
        "North Korea": "PRK",
        "Vietnam": "VNM",
        "Czech Republic": "CZE",
        "Moldova": "MDA",
        "Bolivia": "BOL",
        "Tanzania": "TZA",
        "Venezuela": "VEN",
        "Laos": "LAO",
        "Brunei": "BRN",
        "Cape Verde": "CPV",
        "Swaziland": "SWZ",
        "Macedonia": "MKD",
        "Burma": "MMR",
        "State of Palestine": "PSE",
        "Taiwan": "TWN",
        "Western Sahara": "ESH",
        "Kosovo": "XKX",
        "Somaliland": "SML",
    }
    assert len(aliases) >= 30
    for raw, expected in aliases.items():
        assert resolve_country(raw) == expected


def test_unknown_and_ambiguous_aliases_are_rejected() -> None:
    assert resolve_country("Kurdistan") is None
    assert resolve_country("") is None
    assert resolve_country("Congo") is None
    assert resolve_admin1("Idlib", "Syria") == "SY07"
    assert resolve_admin1("not a place", "Syria") is None


def test_case_names_are_not_hardcoded_in_python_modules() -> None:
    from pathlib import Path

    root = Path(__file__).parents[2] / "src"
    forbidden = ("Türkiye–Syria", "Türkiye", "Syrian Arab Republic")
    for path in root.rglob("*.py"):
        if path.name == "test_ids.py":
            continue
        text = path.read_text(encoding="utf-8")
        assert not any(term in text for term in forbidden), path
