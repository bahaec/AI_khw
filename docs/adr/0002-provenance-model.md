# ADR 0002: Provenance is mandatory on every fact

## Status

Accepted for M1.

## Decision

`Fact` always contains a numeric value, controlled unit, confidence in `[0, 1]`, and a
`Provenance` object. Provenance requires a documented `source_id`, human-readable URL, the
date described by the fact (`as_of`), retrieval timestamp, and one of the methods
`reported`, `derived`, `aggregated`, or `imputed_deterministic`. Deterministic imputation is
allowed only with notes that state its formula.

The schema has no LLM ingestion path: LLM prose cannot construct a `Fact`. Missing values stay
missing and are reported as coverage gaps by later milestones. Confidence is a bounded numeric
field, not an untracked annotation.

## Consequences

Every adapter and derived calculation must carry a citation forward. A value cannot be
conveniently defaulted to zero, silently estimated, or detached from its publication date.
