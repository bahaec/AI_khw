from __future__ import annotations

import pytest

from triage_agent.llm import (
    OfflineReasoner,
    build_reasoner,
    parse_assessment,
    render_prompt,
)
from triage_agent.models import Alert, Evidence, Observable, Verdict

ALERT = Alert(id="A1", rule_name="Beacon detected", host="fin-db-01", src_ip="198.51.100.24")
EVIDENCE = [
    Evidence(
        tool="ip_reputation",
        observable=Observable(type="ip", value="198.51.100.24"),
        summary="known-malicious C2",
        risk_score=92,
    )
]


def test_render_prompt_includes_alert_and_evidence() -> None:
    prompt = render_prompt(ALERT, EVIDENCE)
    assert "Beacon detected" in prompt
    assert "ip_reputation(ip:198.51.100.24) risk=92: known-malicious C2" in prompt
    assert "raw" not in prompt


def test_render_prompt_without_evidence() -> None:
    assert "no enrichment evidence" in render_prompt(ALERT, [])


def test_parse_assessment_accepts_fenced_json() -> None:
    reply = """Sure, here you go:
```json
{"verdict": "malicious", "risk_score": 91, "confidence": 0.8,
 "summary": "C2 beacon", "rationale": ["intel hit"], "recommended_actions": ["isolate"]}
```"""
    assessment = parse_assessment(reply)
    assert assessment.verdict is Verdict.MALICIOUS
    assert assessment.risk_score == 91
    assert assessment.recommended_actions == ["isolate"]


def test_parse_assessment_accepts_surrounding_prose() -> None:
    reply = (
        'Analysis: {"verdict": "benign", "risk_score": 2, '
        '"confidence": 0.9, "summary": "ok"} done'
    )
    assert parse_assessment(reply).verdict is Verdict.BENIGN


@pytest.mark.parametrize(
    "reply",
    [
        "no json at all",
        '{"verdict": "definitely-bad", "risk_score": 2, "confidence": 0.5, "summary": "x"}',
        '{"verdict": "benign", "risk_score": 900, "confidence": 0.5, "summary": "x"}',
    ],
)
def test_parse_assessment_rejects_invalid_replies(reply: str) -> None:
    with pytest.raises(ValueError):
        parse_assessment(reply)


def test_offline_reasoner_is_deterministic() -> None:
    first = OfflineReasoner().assess(ALERT, EVIDENCE)
    second = OfflineReasoner().assess(ALERT, EVIDENCE)
    assert first == second
    assert first.verdict is Verdict.MALICIOUS
    assert 0.0 < first.confidence <= 0.9


def test_offline_reasoner_without_signals_is_benign() -> None:
    assessment = OfflineReasoner().assess(Alert(id="A2", rule_name="noise"), [])
    assert assessment.verdict is Verdict.BENIGN
    assert "no enrichment tool returned a positive risk signal" in assessment.rationale


def test_build_reasoner_selection(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert isinstance(build_reasoner("auto"), OfflineReasoner)
    assert isinstance(build_reasoner("offline"), OfflineReasoner)
    with pytest.raises(ValueError, match="unknown provider"):
        build_reasoner("llama")
