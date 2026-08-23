# ADR 0001: Canonical identifiers and explicit ambiguity

## Status

Accepted for M1.

## Decision

ISO alpha-3 is the canonical country key and numeric M49 is retained for joins and audits.
Administrative areas use OCHA COD p-codes. The committed `data/countries.tsv` covers the
global ISO registry plus explicit records for disputed and dependent territories. Every row
contains an identity policy and `source_id`; it is not silently merged into an administering
state.

Alias resolution is exact after Unicode/case/punctuation normalization. A raw value that is
unknown or maps to more than one ISO3 returns `None`. Fuzzy matching is intentionally absent:
an unresolved location is a rejects-report input, not an invitation to guess.

## Consequences

Adapters can normalize their source-specific identifiers once and share stable keys. The
registry is global even though matching is case-scoped. New aliases and policy decisions are
reviewable data changes rather than scattered Python literals.
