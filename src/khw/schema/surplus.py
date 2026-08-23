"""Country-level surplus records."""

from datetime import date

from pydantic import BaseModel, ConfigDict, Field, model_validator

from khw.schema.entities import RESOURCES
from khw.schema.facts import Fact


class Surplus(BaseModel):
    model_config = ConfigDict(extra="forbid")

    country_iso3: str = Field(min_length=3, max_length=3)
    resource: str
    quantity: Fact
    period: tuple[date, date]
    baseline_method: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_surplus(self) -> "Surplus":
        if self.resource not in RESOURCES:
            raise ValueError(f"unknown resource: {self.resource}")
        if self.period[0] > self.period[1]:
            raise ValueError("surplus period must be ordered")
        if self.quantity.value < 0:
            raise ValueError("surplus quantity cannot be negative")
        return self
