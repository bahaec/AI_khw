.PHONY: install test lint typecheck fmt run check

install:
	uv venv
	uv pip install -e ".[dev]"

test:
	uv run pytest -q

lint:
	uv run ruff check .

fmt:
	uv run ruff check --fix .
	uv run ruff format .

typecheck:
	uv run mypy

run:
	uv run triage run

check: lint typecheck test
