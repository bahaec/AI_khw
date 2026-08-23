"""Country, administrative-area, and resource entities."""

from pydantic import BaseModel, ConfigDict, Field, field_validator

from khw.schema.facts import Fact

RESOURCES = frozenset(
    {"wheat_flour", "staple_food", "drinking_water", "emergency_shelter", "medical_supplies"}
)


class Resource(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    canonical_unit: str

    @field_validator("name")
    @classmethod
    def known_resource(cls, value: str) -> str:
        if value not in RESOURCES:
            raise ValueError(f"unknown resource: {value}")
        return value


class AdminArea(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=1)
    name: str = Field(min_length=1)
    country_iso3: str = Field(min_length=3, max_length=3)
    population: Fact | None = None

    @field_validator("country_iso3")
    @classmethod
    def country_code_uppercase(cls, value: str) -> str:
        value = value.upper()
        if not value.isalpha():
            raise ValueError("country_iso3 must be an ISO-like alphabetic code")
        return value


class Country(BaseModel):
    model_config = ConfigDict(extra="forbid")

    iso3: str = Field(min_length=3, max_length=3)
    m49: int = Field(ge=1, le=999)
    names: list[str] = Field(min_length=1)
    admin1: list[AdminArea] = Field(default_factory=list)

    @field_validator("iso3")
    @classmethod
    def canonical_code(cls, value: str) -> str:
        value = value.upper()
        if not value.isalpha():
            raise ValueError("iso3 must be three alphabetic characters")
        return value
