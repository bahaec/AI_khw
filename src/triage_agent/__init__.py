"""Agentic AI triage for SOC / SIEM alerts."""

from .agent import TriageAgent
from .ingest import load_alerts
from .llm import build_reasoner
from .models import Alert, Disposition, Severity, TriageResult, Verdict

__version__ = "0.1.0"

__all__ = [
    "Alert",
    "Disposition",
    "Severity",
    "TriageAgent",
    "TriageResult",
    "Verdict",
    "build_reasoner",
    "load_alerts",
]
