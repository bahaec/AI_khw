"""Discrete crisis shocks."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from khw.schema.facts import Fact

ShockKind = Literal["earthquake", "flood", "cyclone", "drought", "conflict", "epidemic", "other"]


class Shock(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    kind: ShockKind
    areas: list[str] = Field(min_length=1)
    started_at: datetime
    severity: Fact
    exposed_population: Fact | None = None
