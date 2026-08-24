from __future__ import annotations

import pytest

from triage_agent.agent import TriageAgent, decide_disposition, plan_tool_calls
from triage_agent.ingest import load_alerts
from triage_agent.llm import Assessment, OfflineReasoner, aggregate_risk
from triage_agent.models import Alert, Disposition, Evidence, Observable, Severity, Verdict
from triage_agent.tools import ToolRegistry

SAMPLES = "src/triage_agent/samples/alerts.json"


@pytest.fixture
def alerts() -> dict[str, Alert]:
    return {alert.id: alert for alert in load_alerts(SAMPLES)}


@pytest.fixture
def agent() -> TriageAgent:
    return TriageAgent(reasoner=OfflineReasoner())


def test_plan_covers_every_observable(alerts: dict[str, Alert]) -> None:
    calls = plan_tool_calls(alerts["ALRT-1001"], ToolRegistry())
    assert [name for name, _ in calls] == [
        "ip_reputation",
        "geoip",
        "hash_reputation",
        "asset_lookup",
        "user_context",
        "command_line_analysis",
        "mitre_lookup",
    ]


def test_plan_is_deduplicated() -> None:
    alert = Alert(id="a", rule_name="r", src_ip="10.0.0.1", dest_ip="10.0.0.1")
    calls = plan_tool_calls(alert, ToolRegistry())
    assert [name for name, _ in calls] == ["ip_reputation", "geoip", "mitre_lookup"]


def test_plan_skips_tools_missing_from_registry() -> None:
    registry = ToolRegistry(tools=[])
    assert plan_tool_calls(Alert(id="a", rule_name="r", src_ip="1.1.1.1"), registry) == []


def test_credential_dumping_alert_is_escalated(
    agent: TriageAgent, alerts: dict[str, Alert]
) -> None:
    result = agent.triage(alerts["ALRT-1001"])
    assert result.verdict is Verdict.MALICIOUS
    assert result.disposition is Disposition.ESCALATE
    assert result.risk_score >= 90
    assert {t.technique_id for t in result.mitre} == {"T1003"}
    assert any("Isolate host fin-db-01" in action for action in result.recommended_actions)
    assert len(result.tool_calls) == 7


def test_benign_alert_is_auto_closed(agent: TriageAgent, alerts: dict[str, Alert]) -> None:
    result = agent.triage(alerts["ALRT-1005"])
    assert result.verdict is Verdict.BENIGN
    assert result.disposition is Disposition.AUTO_CLOSE


def test_triage_all_sorts_by_risk_descending(agent: TriageAgent, alerts: dict[str, Alert]) -> None:
    results = agent.triage_all(list(alerts.values()))
    scores = [result.risk_score for result in results]
    assert scores == sorted(scores, reverse=True)
    assert len(results) == len(alerts)


def test_tool_errors_are_recorded_not_raised(agent: TriageAgent) -> None:
    evidence, trace = agent.run_tools([("ip_reputation", {}), ("nope", {})])
    assert evidence == []
    assert "error: missing or empty argument 'ip'" in trace[0]
    assert "unknown tool" in trace[1]


def test_reasoner_failure_falls_back_to_heuristic(alerts: dict[str, Alert]) -> None:
    class BrokenReasoner:
        name = "broken"

        def assess(self, alert: Alert, evidence: list[Evidence]) -> Assessment:
            raise RuntimeError("provider exploded")

    result = TriageAgent(reasoner=BrokenReasoner()).triage(alerts["ALRT-1001"])
    assert result.verdict is Verdict.MALICIOUS
    assert result.confidence <= 0.5
    assert any("provider exploded" in item for item in result.rationale)


@pytest.mark.parametrize(
    ("verdict", "risk", "expected"),
    [
        (Verdict.MALICIOUS, 100, Disposition.ESCALATE),
        (Verdict.SUSPICIOUS, 60, Disposition.INVESTIGATE),
        (Verdict.SUSPICIOUS, 45, Disposition.MONITOR),
        (Verdict.INCONCLUSIVE, 20, Disposition.INVESTIGATE),
        (Verdict.BENIGN, 30, Disposition.MONITOR),
        (Verdict.BENIGN, 5, Disposition.AUTO_CLOSE),
    ],
)
def test_decide_disposition(verdict: Verdict, risk: int, expected: Disposition) -> None:
    assert decide_disposition(verdict, risk) is expected


def test_aggregate_risk_lets_strongest_signal_dominate() -> None:
    alert = Alert(id="a", rule_name="r", severity=Severity.LOW)

    def evidence(score: int) -> Evidence:
        return Evidence(
            tool="t", observable=Observable(type="ip", value="1.1.1.1"), summary="s",
            risk_score=score,
        )

    one_strong = aggregate_risk(alert, [evidence(90)])
    many_weak = aggregate_risk(alert, [evidence(20)] * 6)
    assert one_strong > many_weak
    assert aggregate_risk(alert, []) == 5
    assert aggregate_risk(alert, [evidence(100)] * 5) == 100
