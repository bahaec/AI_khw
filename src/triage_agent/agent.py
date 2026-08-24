"""The triage agent: a small, auditable plan -> act -> reason -> decide loop.

    plan_tool_calls   pick enrichment tools from the alert's observables
    run_tools         execute them, collecting Evidence (the "act" step)
    Reasoner.assess   classify the alert from alert + evidence
    decide_disposition  map verdict/risk onto an analyst-facing next step

Each step is a pure function, so a single alert can be replayed and unit tested
without an LLM or network access.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .llm import Assessment, OfflineReasoner, Reasoner
from .models import (
    Alert,
    Disposition,
    Evidence,
    MitreTechnique,
    TriageResult,
    Verdict,
)
from .tools import ToolRegistry

ToolCall = tuple[str, dict[str, str]]


def plan_tool_calls(alert: Alert, registry: ToolRegistry) -> list[ToolCall]:
    """Choose which enrichment tools to run for ``alert``, in priority order."""
    calls: list[ToolCall] = []

    def add(name: str, arguments: dict[str, str]) -> None:
        if name in registry and (name, arguments) not in calls:
            calls.append((name, arguments))

    for ip in (alert.src_ip, alert.dest_ip):
        if ip:
            add("ip_reputation", {"ip": ip})
            add("geoip", {"ip": ip})
    if alert.domain:
        add("domain_reputation", {"domain": alert.domain})
    if alert.file_hash:
        add("hash_reputation", {"sha256": alert.file_hash})
    if alert.host:
        add("asset_lookup", {"host": alert.host})
    if alert.user:
        add("user_context", {"user": alert.user})
    if alert.command_line:
        add("command_line_analysis", {"command_line": alert.command_line})
    mitre_text = " ".join(filter(None, [alert.rule_name, alert.description, alert.command_line]))
    add("mitre_lookup", {"text": mitre_text})
    return calls


def decide_disposition(verdict: Verdict, risk_score: int) -> Disposition:
    """Map a verdict and risk score onto the analyst's next step."""
    if verdict is Verdict.MALICIOUS:
        return Disposition.ESCALATE
    if verdict is Verdict.SUSPICIOUS:
        return Disposition.INVESTIGATE if risk_score >= 55 else Disposition.MONITOR
    if verdict is Verdict.INCONCLUSIVE:
        return Disposition.INVESTIGATE
    return Disposition.MONITOR if risk_score >= 25 else Disposition.AUTO_CLOSE


def extract_techniques(evidence: list[Evidence]) -> list[MitreTechnique]:
    techniques: dict[str, MitreTechnique] = {}
    for item in evidence:
        for payload in item.data.get("techniques", []) or []:
            technique = MitreTechnique.model_validate(payload)
            techniques.setdefault(technique.technique_id, technique)
    return list(techniques.values())


@dataclass
class TriageAgent:
    """Runs the triage loop over one or many alerts."""

    registry: ToolRegistry = field(default_factory=ToolRegistry)
    reasoner: Reasoner = field(default_factory=OfflineReasoner)

    def run_tools(self, calls: list[ToolCall]) -> tuple[list[Evidence], list[str]]:
        evidence: list[Evidence] = []
        trace: list[str] = []
        for name, arguments in calls:
            argument_text = ", ".join(f"{k}={v}" for k, v in arguments.items())
            try:
                evidence.append(self.registry.call(name, dict(arguments)))
                trace.append(f"{name}({argument_text})")
            except (KeyError, ValueError) as exc:
                trace.append(f"{name}({argument_text}) -> error: {exc}")
        return evidence, trace

    def triage(self, alert: Alert) -> TriageResult:
        evidence, trace = self.run_tools(plan_tool_calls(alert, self.registry))
        assessment = self._assess(alert, evidence)
        return TriageResult(
            alert_id=alert.id,
            verdict=assessment.verdict,
            disposition=decide_disposition(assessment.verdict, assessment.risk_score),
            confidence=assessment.confidence,
            risk_score=assessment.risk_score,
            summary=assessment.summary,
            rationale=assessment.rationale,
            recommended_actions=assessment.recommended_actions,
            mitre=extract_techniques(evidence),
            evidence=evidence,
            tool_calls=trace,
            model=self.reasoner.name,
        )

    def triage_all(self, alerts: list[Alert]) -> list[TriageResult]:
        results = [self.triage(alert) for alert in alerts]
        results.sort(key=lambda result: result.risk_score, reverse=True)
        return results

    def _assess(self, alert: Alert, evidence: list[Evidence]) -> Assessment:
        """Reason over the evidence, falling back to the heuristic on failure."""
        try:
            return self.reasoner.assess(alert, evidence)
        except Exception as exc:  # noqa: BLE001 - provider errors must not lose the alert
            fallback = OfflineReasoner().assess(alert, evidence)
            fallback.rationale.append(
                f"LLM reasoning failed ({type(exc).__name__}: {exc}); used offline heuristic"
            )
            fallback.confidence = min(fallback.confidence, 0.5)
            return fallback
