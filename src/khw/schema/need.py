"""Humanitarian need records."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from khw.schema.entities import RESOURCES
from khw.schema.facts import Fact


class Need(BaseModel):
    model_config = ConfigDict(extra="forbid")

    admin_area: str = Field(min_length=1)
    resource: str
    quantity: Fact
    period: tuple[date, date]
    severity: Literal[1, 2, 3, 4, 5] | None = None
    people_affected: Fact | None = None

    @model_validator(mode="after")
    def validate_need(self) -> "Need":
        if self.resource not in RESOURCES:
            raise ValueError(f"unknown resource: {self.resource}")
        if self.period[0] > self.period[1]:
            raise ValueError("need period must be ordered")
        if self.quantity.value < 0:
            raise ValueError("need quantity cannot be negative")
        return self
