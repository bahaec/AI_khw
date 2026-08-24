"""Provider-agnostic LLM access with a deterministic offline fallback.

The agent never depends on a network call: when no API key is configured it uses
:class:`OfflineReasoner`, a rule-based reasoner that produces the same
:class:`Assessment` shape as the LLM-backed reasoners. That keeps the pipeline
runnable in CI and in air-gapped environments.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Protocol

from pydantic import BaseModel, Field, ValidationError

from .models import Alert, Evidence, Verdict

SYSTEM_PROMPT = """You are a tier-2 SOC analyst triaging a single SIEM alert.
You receive the normalized alert and the output of enrichment tools that have
already been executed. Decide whether the alert is benign, suspicious,
malicious, or inconclusive, and justify the call using only the evidence given.

Rules:
- Never invent indicators, tool output, or intel that is not in the evidence.
- Weigh asset criticality and account privilege when scoring risk.
- If the evidence is thin, say so and return "inconclusive" with low confidence.
- Recommended actions must be concrete and safe for an analyst to run.

Reply with JSON only, matching this schema:
{"verdict": "benign|suspicious|malicious|inconclusive",
 "risk_score": 0-100,
 "confidence": 0.0-1.0,
 "summary": "two sentences max",
 "rationale": ["evidence-grounded bullet", "..."],
 "recommended_actions": ["actionable next step", "..."]}"""


class Assessment(BaseModel):
    """The reasoning step's structured output."""

    verdict: Verdict
    risk_score: int = Field(..., ge=0, le=100)
    confidence: float = Field(..., ge=0.0, le=1.0)
    summary: str
    rationale: list[str] = Field(default_factory=list)
    recommended_actions: list[str] = Field(default_factory=list)


class Reasoner(Protocol):
    """Anything that can turn alert + evidence into an :class:`Assessment`."""

    name: str

    def assess(self, alert: Alert, evidence: list[Evidence]) -> Assessment: ...


def render_prompt(alert: Alert, evidence: list[Evidence]) -> str:
    lines = [
        "## Alert",
        json.dumps(alert.model_dump(mode="json", exclude={"raw"}), indent=2),
        "",
        "## Enrichment evidence",
    ]
    if not evidence:
        lines.append("(no enrichment evidence was produced)")
    for item in evidence:
        lines.append(
            f"- {item.tool}({item.observable.key()}) risk={item.risk_score}: {item.summary}"
        )
    return "\n".join(lines)


def parse_assessment(text: str) -> Assessment:
    """Parse a model reply into an :class:`Assessment`, tolerating code fences."""
    candidate = text.strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)```", candidate, re.DOTALL)
    if fenced:
        candidate = fenced.group(1).strip()
    if not candidate.startswith("{"):
        start, end = candidate.find("{"), candidate.rfind("}")
        if start == -1 or end <= start:
            raise ValueError(f"model reply contains no JSON object: {text[:200]!r}")
        candidate = candidate[start : end + 1]
    try:
        return Assessment.model_validate(json.loads(candidate))
    except (json.JSONDecodeError, ValidationError) as exc:
        raise ValueError(f"could not parse model reply as an Assessment: {exc}") from exc


class OfflineReasoner:
    """Rule-based reasoner used when no LLM provider is configured."""

    name = "offline-heuristic"

    #: risk score thresholds for each verdict, highest first
    THRESHOLDS: tuple[tuple[int, Verdict], ...] = (
        (70, Verdict.MALICIOUS),
        (40, Verdict.SUSPICIOUS),
        (15, Verdict.INCONCLUSIVE),
    )

    def assess(self, alert: Alert, evidence: list[Evidence]) -> Assessment:
        risk_score = aggregate_risk(alert, evidence)
        verdict = Verdict.BENIGN
        for threshold, candidate in self.THRESHOLDS:
            if risk_score >= threshold:
                verdict = candidate
                break

        signals = [item for item in evidence if item.risk_score > 0]
        signals.sort(key=lambda item: item.risk_score, reverse=True)
        rationale = [f"{item.summary} (risk {item.risk_score})" for item in signals[:5]]
        rationale.append(f"rule '{alert.rule_name}' fired at severity {alert.severity.value}")
        if not signals:
            rationale.append("no enrichment tool returned a positive risk signal")

        confidence = 0.4 + 0.1 * min(len(signals), 4)
        if verdict is Verdict.INCONCLUSIVE:
            confidence = min(confidence, 0.5)

        summary = (
            f"{alert.summary_line()} scored {risk_score}/100 after "
            f"{len(evidence)} enrichment lookups; assessed as {verdict.value}."
        )
        return Assessment(
            verdict=verdict,
            risk_score=risk_score,
            confidence=round(min(confidence, 0.9), 2),
            summary=summary,
            rationale=rationale,
            recommended_actions=recommend_actions(alert, verdict, signals),
        )


class OpenAIReasoner:
    """Reasoner backed by an OpenAI chat-completions model."""

    def __init__(self, model: str = "gpt-4o-mini", api_key: str | None = None) -> None:
        from openai import OpenAI

        self.name = f"openai:{model}"
        self.model = model
        self._client = OpenAI(api_key=api_key or os.environ["OPENAI_API_KEY"])

    def assess(self, alert: Alert, evidence: list[Evidence]) -> Assessment:
        response = self._client.chat.completions.create(
            model=self.model,
            temperature=0,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": render_prompt(alert, evidence)},
            ],
        )
        return parse_assessment(response.choices[0].message.content or "")


class AnthropicReasoner:
    """Reasoner backed by an Anthropic messages model."""

    def __init__(self, model: str = "claude-sonnet-4-5", api_key: str | None = None) -> None:
        import anthropic

        self.name = f"anthropic:{model}"
        self.model = model
        self._client = anthropic.Anthropic(api_key=api_key or os.environ["ANTHROPIC_API_KEY"])

    def assess(self, alert: Alert, evidence: list[Evidence]) -> Assessment:
        response = self._client.messages.create(
            model=self.model,
            max_tokens=1024,
            temperature=0,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": render_prompt(alert, evidence)}],
        )
        chunks = [block.text for block in response.content if getattr(block, "type", "") == "text"]
        return parse_assessment("\n".join(chunks))


def aggregate_risk(alert: Alert, evidence: list[Evidence]) -> int:
    """Combine severity and evidence risk into a single 0-100 score.

    The highest single signal dominates; weaker corroborating signals add a
    decaying bonus so that many small hits cannot outrank one strong hit.
    """
    severity_base = {"info": 0, "low": 5, "medium": 10, "high": 20, "critical": 30}
    score = float(severity_base.get(alert.severity.value, 10))
    ranked = sorted((item.risk_score for item in evidence), reverse=True)
    if ranked:
        score = max(score, float(ranked[0]))
        for position, value in enumerate(ranked[1:], start=1):
            score += value / (2 ** position + 1)
    return max(0, min(100, round(score)))


def recommend_actions(alert: Alert, verdict: Verdict, signals: list[Evidence]) -> list[str]:
    """Concrete next steps, ordered from containment to documentation."""
    actions: list[str] = []
    tools_used = {item.tool for item in signals}

    if verdict is Verdict.MALICIOUS:
        if alert.host:
            actions.append(f"Isolate host {alert.host} from the network and snapshot volatile data")
        if alert.user:
            actions.append(f"Disable {alert.user} sessions and force a credential reset")
        if "ip_reputation" in tools_used and alert.src_ip:
            actions.append(f"Block {alert.src_ip} at the perimeter firewall and proxy")
        actions.append("Open an incident ticket and page the on-call incident responder")
    elif verdict is Verdict.SUSPICIOUS:
        if alert.host:
            actions.append(f"Pull 24h of EDR process and network telemetry for {alert.host}")
        if alert.user:
            actions.append(f"Confirm the activity with {alert.user} and review their recent logons")
        actions.append("Hunt for the same indicators across the estate before closing")
    elif verdict is Verdict.INCONCLUSIVE:
        actions.append("Request additional log sources; current evidence is insufficient")
        actions.append("Re-run triage once EDR or proxy logs are attached to the alert")
    else:
        actions.append("Close as benign and record the tuning rationale on the detection rule")

    actions.append(f"Document the triage outcome on alert {alert.id}")
    return actions


def build_reasoner(provider: str = "auto", model: str | None = None) -> Reasoner:
    """Return a reasoner for ``provider``.

    ``auto`` prefers Anthropic, then OpenAI, then the offline heuristic,
    based on which API keys are present in the environment.
    """
    provider = provider.lower()
    if provider == "offline":
        return OfflineReasoner()
    if provider == "openai":
        return OpenAIReasoner(model=model or "gpt-4o-mini")
    if provider == "anthropic":
        return AnthropicReasoner(model=model or "claude-sonnet-4-5")
    if provider != "auto":
        raise ValueError(f"unknown provider {provider!r}; use auto, offline, openai or anthropic")

    for env_var, factory in (
        ("ANTHROPIC_API_KEY", lambda: AnthropicReasoner(model=model or "claude-sonnet-4-5")),
        ("OPENAI_API_KEY", lambda: OpenAIReasoner(model=model or "gpt-4o-mini")),
    ):
        if os.environ.get(env_var):
            try:
                return factory()
            except ImportError:
                continue
    return OfflineReasoner()


def reasoner_info(reasoner: Reasoner) -> dict[str, Any]:
    return {"name": reasoner.name, "type": type(reasoner).__name__}
