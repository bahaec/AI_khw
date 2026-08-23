"""Canonical country and OCHA COD administrative identity resolution."""

import re
import unicodedata
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from khw.schema.entities import AdminArea, Country

_ROOT = Path(__file__).parent / "data"
_COUNTRIES = _ROOT / "countries.tsv"
_ALIASES = _ROOT / "aliases.tsv"
_ADMIN1 = _ROOT / "admin1.tsv"


class CountryIdentity(BaseModel):
    """A sourced canonical country mapping."""

    model_config = ConfigDict(frozen=True)

    iso3: str
    m49: int
    name: str
    source_id: str
    policy: str
    aliases: tuple[str, ...] = ()


class AdminIdentity(BaseModel):
    """A sourced administrative-area mapping."""

    model_config = ConfigDict(frozen=True)

    code: str
    name: str
    country_iso3: str
    aliases: tuple[str, ...]
    source_id: str


def _normalise(raw: str) -> str:
    decomposed = unicodedata.normalize("NFKD", raw).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", decomposed.casefold()).strip()


def _rows(path: Path) -> list[list[str]]:
    rows: list[list[str]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            rows.append(line.split("|"))
    return rows


@lru_cache(maxsize=1)
def country_identities() -> tuple[CountryIdentity, ...]:
    identities: dict[str, CountryIdentity] = {}
    aliases: dict[str, list[str]] = {}
    for iso3, m49, name, source_id, policy in _rows(_COUNTRIES):
        identities[iso3] = CountryIdentity(
            iso3=iso3,
            m49=int(m49),
            name=name,
            source_id=source_id,
            policy=policy,
        )
        aliases.setdefault(_normalise(name), []).append(iso3)
    for raw, candidates, _source_id in _rows(_ALIASES):
        for candidate in candidates.split(","):
            if candidate in identities:
                aliases.setdefault(_normalise(raw), []).append(candidate)
    result: list[CountryIdentity] = []
    for identity in identities.values():
        names = tuple(
            raw
            for raw, candidates, _source_id in _rows(_ALIASES)
            if identity.iso3 in candidates.split(",")
        )
        result.append(identity.model_copy(update={"aliases": names}))
    _country_aliases.update({key: tuple(sorted(set(value))) for key, value in aliases.items()})
    return tuple(sorted(result, key=lambda item: item.iso3))


_country_aliases: dict[str, tuple[str, ...]] = {}


@lru_cache(maxsize=1)
def admin_identities() -> tuple[AdminIdentity, ...]:
    result = []
    for code, name, country_iso3, aliases, source_id in _rows(_ADMIN1):
        result.append(
            AdminIdentity(
                code=code,
                name=name,
                country_iso3=country_iso3,
                aliases=tuple(aliases.split(",")),
                source_id=source_id,
            )
        )
    return tuple(sorted(result, key=lambda item: item.code))


def resolve_country(raw: str) -> str | None:
    """Resolve an exact sourced alias; ambiguity and unknown values return ``None``."""
    country_identities()
    key = _normalise(raw)
    candidates = _country_aliases.get(key, ())
    return candidates[0] if len(candidates) == 1 else None


def resolve_admin1(raw: str, country: str) -> str | None:
    """Resolve an administrative area within a resolved country, never by fuzzy match."""
    country_iso3 = resolve_country(country)
    if country_iso3 is None:
        return None
    key = _normalise(raw)
    candidates = [
        identity.code
        for identity in admin_identities()
        if identity.country_iso3 == country_iso3
        and key in {_normalise(identity.name), *(_normalise(alias) for alias in identity.aliases)}
    ]
    return candidates[0] if len(candidates) == 1 else None


def supported_countries() -> tuple[Country, ...]:
    """Return every globally supported country/territory identity."""
    country_identities()
    by_country: dict[str, list[AdminArea]] = {}
    for area in admin_identities():
        by_country.setdefault(area.country_iso3, []).append(
            AdminArea(code=area.code, name=area.name, country_iso3=area.country_iso3)
        )
    return tuple(
        Country(
            iso3=identity.iso3,
            m49=identity.m49,
            names=[identity.name, *identity.aliases],
            admin1=by_country.get(identity.iso3, []),
        )
        for identity in country_identities()
    )


def country_sources() -> tuple[CountryIdentity, ...]:
    """Return sourced identity records for inspection and audits."""
    return country_identities()
