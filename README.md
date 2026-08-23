# KHW — crisis diplomacy proposal engine

KHW is a decision-support system for crisis diplomacy. It is intended to join authoritative
evidence about humanitarian **needs** and country **surpluses**, then help humans consider
mutually beneficial transfers. The data layer is global; matching will remain case-scoped and
human-in-the-loop. M1 establishes the schemas, identity registry, and local store only.

## Roadmap

| Milestone | Status | Scope |
|---|---|---|
| M1 | **Done** | Schemas, global identity, DuckDB store, inspection CLI |
| M2 | Not built | Offline-first source ingestion and provenance |
| M3 | Not built | Feasibility and corridor evidence |
| M4 | Not built | Deterministic case-scoped matcher |
| M5 | Not built | Agent review and LLM interface |
| M6 | Not built | End-to-end case, reports, and evaluation |
| M7–M13 | Not built | Runtime workflow, monitoring, feedback, and team plumbing |
| M14–M16 | Not built | Read API, UI, and demo media scout |

Nothing after M1 is available in this checkout. In particular, this release does not ingest
data, match countries, call an LLM, expose an API, or run a UI.

## Prerequisites and setup

- Linux or macOS
- [`uv`](https://docs.astral.sh/uv/) (the supported environment manager)
- Python 3.11 or newer provisioned by uv

```console
cp .env.example .env
make setup
make test
uv run khw inspect
```

The commands work without network access after dependencies are provisioned. M1 has no runtime
network calls and no API key requirement.

## Configuration / API keys

Copy `.env.example` to `.env`. The `.env` file is ignored by git and must never be committed.
Configuration is read in one place, `src/khw/config.py`.

| Variable | Purpose |
|---|---|
| `DEVIN_API_KEY` | Engineering/runtime Devin access, consumed only from M7 onward |
| `LLM_API_KEY` | Runtime LLM provider credential, consumed only from M5 onward |
| `LLM_PROVIDER_MODEL` | Provider/model name for the future M5 interface |
| `KHW_DATA_DIR` | Local directory for the DuckDB file and raw caches |
| `KHW_DB_PATH` | Optional explicit DuckDB path; otherwise `KHW_DATA_DIR/khw.duckdb` |
| `KHW_OFFLINE` | Offline mode flag; M1 is fully offline regardless |
| `KHW_DEMO_MODE` | Simulated media demo flag; consumed only from M16 onward |

Do not put real secrets in `.env.example`, source files, test fixtures, or commits. Nothing in
M1 needs a key.

## Repository tour

```text
src/khw/
  config.py       one configuration boundary
  ids.py          global sourced identity and exact alias resolution
  schema/         pydantic v2 boundary models
  store/          DuckDB connection, migrations, and named queries
  cli.py          khw inspect
src/khw/data/     committed identity mappings; root data/ runtime data is gitignored
docs/             source catalogue and architecture decisions
tests/            schema, identity, store, and CLI acceptance tests
```

Administrative identity coverage is global, while M1's admin1 table intentionally contains
only a handful of provinces for the case country, not global admin coverage. Turkish rows use
ISO 3166-2 codes and Syrian rows use OCHA COD p-codes; broader OCHA COD ingestion is an M2
deliverable.

Future ingestion adapters belong in `src/khw/ingest/`, feasibility in `feasibility/`, matching
in `matcher/`, and agent review in `agents/` when those milestones begin. Do not add those
features to M1.

## The five rules

1. **Code computes facts; LLMs only decide, rank, and explain.** No number in any output may
   originate from a language model. If a number is needed and missing, report it as missing —
   never estimate it with an LLM.
2. **Every fact carries provenance.** A fact is `(value, unit, as_of, source_id, source_url,
   confidence, method)`. Facts without provenance fail validation; they do not get defaults.
3. **Determinism by default.** Given the same inputs and seed, the pipeline produces byte-identical
   output. LLM-dependent steps are isolated, cached, and recorded so a run can be replayed offline.
4. **No silent failures.** Never swallow an exception or skip a malformed record without recording
   it in a rejects report with a reason. Partial data must be visible, never quietly dropped.
5. **Every milestone ends in something a non-programmer can run and read.** A command, and a file
   or table they can inspect.

## Identity and empty-state inspection

`khw inspect` shows table counts and the empty facts table. `khw inspect --countries` lists the
global identity registry, including sourced aliases and the explicit policy for disputed or
dependent territories. Since ingestion is not built yet, its data columns intentionally say
**awaiting ingestion** rather than implying that data exists.
