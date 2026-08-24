"""Render triage results as JSON, Markdown, or a Rich console table."""

from __future__ import annotations

import json
from collections import Counter

from rich.console import Console
from rich.markup import escape
from rich.table import Table

from .models import Disposition, TriageResult, Verdict

VERDICT_STYLE: dict[Verdict, str] = {
    Verdict.MALICIOUS: "bold red",
    Verdict.SUSPICIOUS: "yellow",
    Verdict.INCONCLUSIVE: "cyan",
    Verdict.BENIGN: "green",
}


def to_json(results: list[TriageResult]) -> str:
    return json.dumps([result.model_dump(mode="json") for result in results], indent=2)


def verdict_counts(results: list[TriageResult]) -> Counter[str]:
    return Counter(result.verdict.value for result in results)


def to_markdown(results: list[TriageResult]) -> str:
    counts = verdict_counts(results)
    lines = [
        "# Alert triage report",
        "",
        f"**Alerts triaged:** {len(results)}  ",
        "**Verdicts:** "
        + (", ".join(f"{name} {count}" for name, count in sorted(counts.items())) or "none"),
        "",
        "| Alert | Verdict | Risk | Confidence | Disposition | Summary |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for result in results:
        lines.append(
            f"| {result.alert_id} | {result.verdict.value} | {result.risk_score} "
            f"| {result.confidence:.2f} | {result.disposition.value} "
            f"| {result.summary.replace('|', '/')} |"
        )

    for result in results:
        heading = f"## {result.alert_id} — {result.verdict.value} ({result.risk_score}/100)"
        lines += ["", heading, ""]
        if result.mitre:
            techniques = ", ".join(
                f"{t.technique_id} {t.name} ({t.tactic})" for t in result.mitre
            )
            lines.append(f"**ATT&CK:** {techniques}")
            lines.append("")
        lines.append("**Rationale**")
        lines += [f"- {item}" for item in result.rationale] or ["- (none)"]
        lines += ["", "**Recommended actions**"]
        lines += [f"- {item}" for item in result.recommended_actions] or ["- (none)"]
        lines += ["", "**Evidence**"]
        lines += [
            f"- `{item.tool}` {item.observable.key()} (risk {item.risk_score}): {item.summary}"
            for item in result.evidence
        ] or ["- (none)"]
        lines += ["", f"_Reasoner: {result.model}; tool calls: {len(result.tool_calls)}_"]
    return "\n".join(lines) + "\n"


def print_table(results: list[TriageResult], console: Console | None = None) -> None:
    console = console or Console()
    table = Table(title="Alert triage results", header_style="bold")
    for column in ("Alert", "Verdict", "Risk", "Conf", "Disposition", "ATT&CK", "Summary"):
        table.add_column(column, overflow="fold")
    for result in results:
        table.add_row(
            result.alert_id,
            f"[{VERDICT_STYLE[result.verdict]}]{result.verdict.value}[/]",
            str(result.risk_score),
            f"{result.confidence:.2f}",
            result.disposition.value,
            ", ".join(t.technique_id for t in result.mitre) or "-",
            escape(result.summary),
        )
    console.print(table)

    escalations = [r for r in results if r.disposition is Disposition.ESCALATE]
    if escalations:
        console.print(
            f"\n[bold red]{len(escalations)} alert(s) need escalation:[/] "
            + ", ".join(r.alert_id for r in escalations)
        )
