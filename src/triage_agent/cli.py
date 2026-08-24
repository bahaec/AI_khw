"""Command line interface: ``triage run``, ``triage tools``, ``triage show``."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from .agent import TriageAgent, plan_tool_calls
from .ingest import IngestError, load_alerts
from .llm import build_reasoner
from .models import Disposition
from .report import print_table, to_json, to_markdown
from .tools import ToolRegistry

app = typer.Typer(
    add_completion=False,
    help="Agentic AI triage for SOC alerts: enrich, classify, and report.",
)
console = Console()
error_console = Console(stderr=True)

SAMPLE_ALERTS = Path(__file__).parent / "samples" / "alerts.json"


@app.command()
def run(
    alerts: Annotated[
        Path | None,
        typer.Argument(help="Alert file or directory (JSON/JSONL/CSV). Defaults to the samples."),
    ] = None,
    provider: Annotated[
        str, typer.Option(help="LLM provider: auto, offline, openai, anthropic.")
    ] = "auto",
    model: Annotated[
        str | None, typer.Option(help="Override the provider's default model.")
    ] = None,
    output_format: Annotated[
        str, typer.Option("--format", help="Output format: table, json, markdown.")
    ] = "table",
    out: Annotated[Path | None, typer.Option(help="Write the report to this file too.")] = None,
    min_risk: Annotated[int, typer.Option(help="Only report alerts at or above this risk.")] = 0,
) -> None:
    """Triage every alert in ALERTS and print a report."""
    source = alerts or SAMPLE_ALERTS
    try:
        loaded = load_alerts(source)
    except IngestError as exc:
        error_console.print(f"[bold red]Failed to load alerts:[/] {exc}")
        raise typer.Exit(code=2) from exc
    if not loaded:
        error_console.print(f"[yellow]No alerts found in {source}[/]")
        raise typer.Exit(code=1)

    try:
        agent = TriageAgent(reasoner=build_reasoner(provider, model))
    except ValueError as exc:
        error_console.print(f"[bold red]Invalid provider:[/] {exc}")
        raise typer.Exit(code=2) from exc
    results = [r for r in agent.triage_all(loaded) if r.risk_score >= min_risk]
    if not results and min_risk > 0:
        error_console.print(
            f"[yellow]0 of {len(loaded)} alert(s) scored at or above risk {min_risk}[/]"
        )

    rendered = {"json": to_json, "markdown": to_markdown}.get(output_format)
    if rendered is not None:
        text = rendered(results)
        # printed raw (not via Rich) so piped output is not wrapped or styled
        print(text)
    elif output_format == "table":
        text = to_markdown(results)
        console.print(f"[dim]Reasoner: {agent.reasoner.name} · alerts: {len(results)}[/]")
        print_table(results)
    else:
        error_console.print(f"[bold red]Unknown format:[/] {output_format}")
        raise typer.Exit(code=2)

    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(to_json(results) if out.suffix == ".json" else text, encoding="utf-8")
        console.print(f"[green]Wrote report to {out}[/]")

    if any(r.disposition is Disposition.ESCALATE for r in results):
        raise typer.Exit(code=3)


@app.command()
def tools() -> None:
    """List the enrichment tools available to the agent."""
    registry = ToolRegistry()
    for spec in registry.specs():
        arguments = ", ".join(spec["parameters"]["properties"])
        console.print(f"[bold]{spec['name']}[/]({arguments})\n    {spec['description']}")


@app.command()
def show(
    alerts: Annotated[
        Path | None, typer.Argument(help="Alert file or directory. Defaults to the samples.")
    ] = None,
) -> None:
    """Show normalized alerts and the tool calls the agent would plan."""
    registry = ToolRegistry()
    try:
        loaded = load_alerts(alerts or SAMPLE_ALERTS)
    except IngestError as exc:
        error_console.print(f"[bold red]Failed to load alerts:[/] {exc}")
        raise typer.Exit(code=2) from exc
    for alert in loaded:
        console.print(f"[bold]{alert.id}[/] ", end="")
        console.print(alert.summary_line(), markup=False, highlight=False)
        for name, arguments in plan_tool_calls(alert, registry):
            rendered_args = ", ".join(f"{k}={v}" for k, v in arguments.items())
            console.print(f"    → {name}({rendered_args})", markup=False, highlight=False)


if __name__ == "__main__":
    app()
