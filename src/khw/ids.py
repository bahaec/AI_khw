"""Canonical country and OCHA COD administrative identity resolution."""

import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from types import MappingProxyType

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


@dataclass(frozen=True)
class IdentityIndex:
    """Immutable indexes built together from the committed mapping tables."""

    countries: tuple[CountryIdentity, ...]
    admins: tuple[AdminIdentity, ...]
    country_aliases: Mapping[str, tuple[str, ...]]
    admin_aliases: Mapping[tuple[str, str], tuple[str, ...]]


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
def _identity_index() -> IdentityIndex:
    identities: dict[str, CountryIdentity] = {}
    country_alias_map: dict[str, list[str]] = {}
    aliases_by_iso: dict[str, list[str]] = {}
    for iso3, m49, name, source_id, policy in _rows(_COUNTRIES):
        identities[iso3] = CountryIdentity(
            iso3=iso3,
            m49=int(m49),
            name=name,
            source_id=source_id,
            policy=policy,
        )
        country_alias_map.setdefault(_normalise(name), []).append(iso3)
    for raw, candidates, _source_id in _rows(_ALIASES):
        for candidate in candidates.split(","):
            if candidate in identities:
                country_alias_map.setdefault(_normalise(raw), []).append(candidate)
                aliases_by_iso.setdefault(candidate, []).append(raw)
    countries = tuple(
        sorted(
            (
                identity.model_copy(
                    update={"aliases": tuple(aliases_by_iso.get(identity.iso3, []))}
                )
                for identity in identities.values()
            ),
            key=lambda item: item.iso3,
        )
    )
    admins: list[AdminIdentity] = []
    admin_aliases: dict[tuple[str, str], list[str]] = {}
    for code, name, country_iso3, aliases, source_id in _rows(_ADMIN1):
        identity = AdminIdentity(
            code=code,
            name=name,
            country_iso3=country_iso3,
            aliases=tuple(aliases.split(",")),
            source_id=source_id,
        )
        admins.append(identity)
        for alias in (identity.name, *identity.aliases):
            admin_aliases.setdefault((country_iso3, _normalise(alias)), []).append(code)
    return IdentityIndex(
        countries=countries,
        admins=tuple(sorted(admins, key=lambda item: item.code)),
        country_aliases=MappingProxyType(
            {key: tuple(sorted(set(value))) for key, value in country_alias_map.items()}
        ),
        admin_aliases=MappingProxyType(
            {key: tuple(sorted(set(value))) for key, value in admin_aliases.items()}
        ),
    )


def country_identities() -> tuple[CountryIdentity, ...]:
    return _identity_index().countries


def admin_identities() -> tuple[AdminIdentity, ...]:
    return _identity_index().admins


def resolve_country(raw: str) -> str | None:
    """Resolve an exact sourced alias; ambiguity and unknown values return ``None``."""
    key = _normalise(raw)
    candidates = _identity_index().country_aliases.get(key, ())
    return candidates[0] if len(candidates) == 1 else None


def resolve_admin1(raw: str, country: str) -> str | None:
    """Resolve an administrative area within a resolved country, never by fuzzy match."""
    index = _identity_index()
    country_candidates = index.country_aliases.get(_normalise(country), ())
    if len(country_candidates) != 1:
        return None
    country_iso3 = country_candidates[0]
    candidates = index.admin_aliases.get((country_iso3, _normalise(raw)), ())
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
