.PHONY: setup lint typecheck test inspect

setup:
	uv sync

lint:
	uv run ruff check .
	uv run ruff format --check .

typecheck:
	uv run mypy --strict src

test:
	uv run pytest

inspect:
	uv run khw inspect
