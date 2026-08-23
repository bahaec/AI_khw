"""Provenance-bearing facts and controlled vocabularies."""

import re
from datetime import date, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator

Method = Literal["reported", "derived", "aggregated", "imputed_deterministic"]

# Units are deliberately small and explicit. New units require a schema and ADR change.
UNITS = frozenset(
    {
        "kg",
        "tonne",
        "m3",
        "litre",
        "item",
        "person",
        "person_day",
        "usd",
        "percent",
        "day",
    }
)


def _documented_source_ids() -> set[str]:
    docs = Path(__file__).parents[3] / "docs" / "data_sources.md"
    if not docs.exists():
        return set()
    text = docs.read_text(encoding="utf-8")
    return set(re.findall(r"^source_id:\s*([a-z0-9_-]+)\s*$", text, re.MULTILINE))


class Provenance(BaseModel):
    """The citation and method for a value."""

    model_config = ConfigDict(extra="forbid")

    source_id: str
    source_url: HttpUrl
    as_of: date
    retrieved_at: datetime
    method: Method
    notes: str | None = None

    @field_validator("source_id")
    @classmethod
    def source_must_be_documented(cls, value: str) -> str:
        if value not in _documented_source_ids():
            raise ValueError("source_id must be documented in docs/data_sources.md")
        return value

    @field_validator("notes")
    @classmethod
    def notes_are_not_blank(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("notes must not be blank")
        return value


class Fact(BaseModel):
    """A numeric value that cannot exist without provenance."""

    model_config = ConfigDict(extra="forbid")

    value: float
    unit: str
    confidence: float = Field(ge=0.0, le=1.0)
    provenance: Provenance

    @field_validator("unit")
    @classmethod
    def unit_must_be_controlled(cls, value: str) -> str:
        if value not in UNITS:
            raise ValueError(f"unknown unit: {value}")
        return value

    @model_validator(mode="after")
    def imputation_requires_formula(self) -> "Fact":
        if self.provenance.method == "imputed_deterministic" and not self.provenance.notes:
            raise ValueError("deterministic imputations require notes explaining the formula")
        return self
