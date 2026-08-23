from datetime import UTC, date, datetime

import pytest
from pydantic import ValidationError

from khw.schema.facts import Fact, Provenance


def provenance(method: str = "reported", notes: str | None = None) -> Provenance:
    return Provenance(
        source_id="ipc",
        source_url="https://www.ipcinfo.org/",
        as_of=date(2023, 2, 1),
        retrieved_at=datetime(2023, 2, 2, tzinfo=UTC),
        method=method,  # type: ignore[arg-type]
        notes=notes,
    )


def test_fact_requires_provenance() -> None:
    with pytest.raises(ValidationError):
        Fact(value=1, unit="kg", confidence=0.5)  # type: ignore[call-arg]


def test_fact_rejects_unknown_unit() -> None:
    with pytest.raises(ValidationError):
        Fact(value=1, unit="mystery", confidence=0.5, provenance=provenance())


def test_confidence_is_bounded() -> None:
    with pytest.raises(ValidationError):
        Fact(value=1, unit="kg", confidence=1.1, provenance=provenance())
    with pytest.raises(ValidationError):
        Fact(value=1, unit="kg", confidence=-0.1, provenance=provenance())


def test_deterministic_imputation_requires_notes() -> None:
    with pytest.raises(ValidationError):
        Fact(
            value=1,
            unit="kg",
            confidence=0.5,
            provenance=provenance("imputed_deterministic"),
        )


def test_deterministic_imputation_accepts_formula_notes() -> None:
    fact = Fact(
        value=1,
        unit="kg",
        confidence=0.5,
        provenance=provenance("imputed_deterministic", "three-year median"),
    )
    assert fact.provenance.method == "imputed_deterministic"
