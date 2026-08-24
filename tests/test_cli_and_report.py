from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from triage_agent.agent import TriageAgent
from triage_agent.cli import app
from triage_agent.ingest import load_alerts
from triage_agent.llm import OfflineReasoner
from triage_agent.report import to_json, to_markdown, verdict_counts

SAMPLES = "src/triage_agent/samples/alerts.json"
runner = CliRunner()


def _results() -> list:
    agent = TriageAgent(reasoner=OfflineReasoner())
    return agent.triage_all(load_alerts(SAMPLES))


def test_to_json_roundtrips() -> None:
    payload = json.loads(to_json(_results()))
    assert len(payload) == 6
    assert {"alert_id", "verdict", "risk_score", "evidence"} <= set(payload[0])


def test_to_markdown_has_summary_and_detail_sections() -> None:
    markdown = to_markdown(_results())
    assert markdown.startswith("# Alert triage report")
    assert "**Alerts triaged:** 6" in markdown
    assert "## ALRT-1001" in markdown
    assert "Recommended actions" in markdown


def test_verdict_counts() -> None:
    counts = verdict_counts(_results())
    assert sum(counts.values()) == 6
    assert counts["malicious"] >= 1


def test_cli_run_escalation_exit_code() -> None:
    result = runner.invoke(app, ["run", "--provider", "offline"])
    assert result.exit_code == 3, result.output
    assert "ALRT-1001" in result.output


def test_cli_run_json_output_and_file(tmp_path: Path) -> None:
    out = tmp_path / "report.json"
    result = runner.invoke(
        app,
        ["run", SAMPLES, "--provider", "offline", "--format", "json", "--out", str(out)],
    )
    assert result.exit_code == 3, result.output
    assert len(json.loads(out.read_text())) == 6


def test_cli_run_min_risk_filters(tmp_path: Path) -> None:
    out = tmp_path / "high.json"
    runner.invoke(
        app,
        ["run", SAMPLES, "--provider", "offline", "--format", "json", "--min-risk", "70",
         "--out", str(out)],
    )
    payload = json.loads(out.read_text())
    assert payload
    assert all(item["risk_score"] >= 70 for item in payload)


def test_cli_run_rejects_bad_input(tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text("{oops")
    assert runner.invoke(app, ["run", str(bad)]).exit_code == 2


def test_cli_run_unknown_format() -> None:
    result = runner.invoke(app, ["run", SAMPLES, "--format", "xml"])
    assert result.exit_code == 2


def test_cli_tools_and_show() -> None:
    tools_result = runner.invoke(app, ["tools"])
    assert tools_result.exit_code == 0
    assert "ip_reputation" in tools_result.output

    show_result = runner.invoke(app, ["show", SAMPLES])
    assert show_result.exit_code == 0
    assert "ALRT-1001" in show_result.output
    assert "asset_lookup" in show_result.output


def test_cli_run_rejects_unknown_provider() -> None:
    result = runner.invoke(app, ["run", SAMPLES, "--provider", "bogus"])
    assert result.exit_code == 2


def test_cli_show_keeps_severity_tag() -> None:
    result = runner.invoke(app, ["show", SAMPLES])
    assert "[high]" in result.output
