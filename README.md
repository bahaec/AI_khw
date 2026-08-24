# SOC Alert Triage Agent

An agentic AI pipeline that triages SIEM/EDR alerts the way a tier-2 analyst would:
it normalizes the alert, calls enrichment tools, reasons over the collected evidence,
and emits a verdict, a risk score, MITRE ATT&CK mapping, and concrete next actions.

It runs **with or without an LLM API key**. With no key it uses a deterministic
rule-based reasoner, so the pipeline is fully testable and works air-gapped.

```
alerts.json ─► ingest ─► plan tool calls ─► run enrichment tools ─► reason ─► decide ─► report
              (normalize)  (which lookups?)   (Evidence objects)     (LLM or    (verdict →
                                                                    heuristic)  disposition)
```

## Quick start

```bash
uv venv && uv pip install -e ".[dev]"

uv run triage tools                      # list enrichment tools
uv run triage show                       # normalized alerts + planned tool calls
uv run triage run                        # triage the bundled sample alerts
uv run triage run alerts.csv --format markdown --out report.md
```

Use a real model by setting a key (`provider=auto` picks it up automatically):

```bash
export ANTHROPIC_API_KEY=...      # or OPENAI_API_KEY
uv run triage run --provider anthropic
uv run triage run --provider offline   # force the deterministic reasoner
```

`triage run` exits `3` when at least one alert needs escalation, `2` on bad input,
`1` when no alerts were found — so it can gate a pipeline.

## How the agent works

| Step | Code | What it does |
| --- | --- | --- |
| Ingest | `ingest.py` | Reads JSON/JSONL/CSV, maps ~40 vendor field aliases (`srcip`, `@timestamp`, `cmdline`, …) onto the `Alert` schema |
| Plan | `agent.plan_tool_calls` | Derives tool calls from the alert's observables (IPs, domain, hash, host, user, command line) |
| Act | `agent.run_tools` | Executes tools, each returning an `Evidence` object with a 0-100 risk score; tool errors are captured in the trace instead of aborting |
| Reason | `llm.py` | `OfflineReasoner`, `OpenAIReasoner` or `AnthropicReasoner` turn alert + evidence into an `Assessment` (verdict, risk, confidence, rationale, actions) |
| Decide | `agent.decide_disposition` | Maps verdict + risk onto `auto_close` / `monitor` / `investigate` / `escalate` |
| Report | `report.py` | Rich table, Markdown, or JSON |

Risk aggregation (`llm.aggregate_risk`) lets the strongest single signal dominate and
adds a decaying bonus for corroborating signals, so a pile of weak hits can never
outrank one high-confidence intel match.

If an LLM call fails or returns unparseable output, the agent falls back to the
offline heuristic, caps confidence at 0.5, and records why in the rationale — an
alert is never silently dropped.

## Enrichment tools

`ip_reputation`, `geoip`, `domain_reputation`, `hash_reputation`, `asset_lookup`
(CMDB criticality/exposure), `user_context` (privilege, MFA), `command_line_analysis`
(encoded PowerShell, LSASS access, shadow-copy deletion, …), `mitre_lookup`.

Tools are plain `(IntelStore, args) -> Evidence` functions registered in
`tools.DEFAULT_TOOLS` and exported to the LLM as JSON-schema function specs via
`ToolRegistry.specs()`.

## Swapping in real intel sources

All lookups go through `intel.IntelStore`, backed by fabricated YAML fixtures in
`src/triage_agent/intel/`. Point the agent at production data by implementing the
same methods (`ip`, `domain`, `file_hash`, `host`, `user`, `geo`, `techniques`)
against VirusTotal, MISP, OpenCTI, or your CMDB, then pass it in:

```python
from triage_agent import TriageAgent, load_alerts
from triage_agent.tools import ToolRegistry

agent = TriageAgent(registry=ToolRegistry(store=MyIntelStore()))
for result in agent.triage_all(load_alerts("alerts.json")):
    print(result.alert_id, result.verdict, result.risk_score)
```

## Development

```bash
make test        # pytest
make lint        # ruff
make typecheck   # mypy --strict
```

## Scope

Defensive only: the agent reads alerts and recommends analyst actions. It performs
no active scanning, exploitation, or automated containment. All bundled intel,
CMDB, and identity data is fabricated sample data.
