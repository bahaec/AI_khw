"""Core data models for the alert triage pipeline."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class Severity(str, Enum):
    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Verdict(str, Enum):
    BENIGN = "benign"
    SUSPICIOUS = "suspicious"
    MALICIOUS = "malicious"
    INCONCLUSIVE = "inconclusive"


class Disposition(str, Enum):
    """What a human analyst should do next."""

    AUTO_CLOSE = "auto_close"
    MONITOR = "monitor"
    INVESTIGATE = "investigate"
    ESCALATE = "escalate"


class Observable(BaseModel):
    """An atomic indicator extracted from an alert."""

    type: str
    value: str

    def key(self) -> str:
        return f"{self.type}:{self.value}"


class Alert(BaseModel):
    """A normalized SIEM alert."""

    id: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    source: str = "unknown"
    rule_name: str
    severity: Severity = Severity.MEDIUM
    description: str = ""
    src_ip: str | None = None
    dest_ip: str | None = None
    user: str | None = None
    host: str | None = None
    process: str | None = None
    command_line: str | None = None
    file_hash: str | None = None
    domain: str | None = None
    url: str | None = None
    raw: dict[str, Any] = Field(default_factory=dict)

    def observables(self) -> list[Observable]:
        pairs: list[tuple[str, str | None]] = [
            ("ip", self.src_ip),
            ("ip", self.dest_ip),
            ("user", self.user),
            ("host", self.host),
            ("process", self.process),
            ("sha256", self.file_hash),
            ("domain", self.domain),
            ("url", self.url),
        ]
        seen: set[str] = set()
        out: list[Observable] = []
        for kind, value in pairs:
            if not value:
                continue
            obs = Observable(type=kind, value=value)
            if obs.key() in seen:
                continue
            seen.add(obs.key())
            out.append(obs)
        return out

    def summary_line(self) -> str:
        parts = [f"[{self.severity.value}] {self.rule_name}"]
        if self.host:
            parts.append(f"host={self.host}")
        if self.user:
            parts.append(f"user={self.user}")
        if self.src_ip:
            parts.append(f"src_ip={self.src_ip}")
        return " ".join(parts)


class Evidence(BaseModel):
    """One enrichment result, produced by a single tool call."""

    tool: str
    observable: Observable
    summary: str
    risk_score: int = Field(0, ge=0, le=100)
    data: dict[str, Any] = Field(default_factory=dict)


class MitreTechnique(BaseModel):
    technique_id: str
    name: str
    tactic: str


class TriageResult(BaseModel):
    """The agent's final answer for a single alert."""

    alert_id: str
    verdict: Verdict
    disposition: Disposition
    confidence: float = Field(..., ge=0.0, le=1.0)
    risk_score: int = Field(..., ge=0, le=100)
    summary: str
    rationale: list[str] = Field(default_factory=list)
    recommended_actions: list[str] = Field(default_factory=list)
    mitre: list[MitreTechnique] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)
    tool_calls: list[str] = Field(default_factory=list)
    model: str = "offline-heuristic"
