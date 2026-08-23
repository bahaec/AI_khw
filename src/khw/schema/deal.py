"""Matcher and proposal models, defined before their producing pipeline exists."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from khw.schema.entities import RESOURCES
from khw.schema.facts import UNITS, Fact, Provenance


class FeasibilityScore(BaseModel):
    model_config = ConfigDict(extra="forbid")

    score: float = Field(ge=0.0, le=1.0)
    components: dict[str, float] = Field(default_factory=dict)
    blockers: list[str] = Field(default_factory=list)


class WelfareEstimate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: float = Field(ge=0.0)
    unit: Literal["person_day"]
    method: str = Field(min_length=1)


class Candidate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    donor_iso3: str = Field(min_length=3, max_length=3)
    recipient_area: str = Field(min_length=1)
    resource: str
    quantity: float = Field(ge=0.0)
    unit: str
    need_refs: list[str]
    surplus_refs: list[str]
    feasibility: FeasibilityScore
    welfare: WelfareEstimate
    cost_usd: Fact | None = None
    score: float

    @model_validator(mode="after")
    def validate_candidate(self) -> "Candidate":
        if self.resource not in RESOURCES:
            raise ValueError(f"unknown resource: {self.resource}")
        if self.unit not in UNITS:
            raise ValueError(f"unknown unit: {self.unit}")
        return self


class Verdict(BaseModel):
    model_config = ConfigDict(extra="forbid")

    party: str = Field(min_length=3, max_length=3)
    decision: Literal["accept", "decline", "counter"]
    rationale: str
    counter: Candidate | None = None
    violated_constraints: list[str]

    @model_validator(mode="after")
    def counter_requires_counter_decision(self) -> "Verdict":
        if self.decision == "counter" and self.counter is None:
            raise ValueError("counter decision requires a counter candidate")
        if self.decision != "counter" and self.counter is not None:
            raise ValueError("only counter decisions may include a counter candidate")
        return self


class Proposal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    candidate: Candidate
    verdicts: list[Verdict]
    brief_markdown: str
    evidence: list[Provenance]
    oldest_evidence_days: int = Field(ge=0)
    generated_at: datetime
    run_id: str = Field(min_length=1)
