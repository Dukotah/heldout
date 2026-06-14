.PHONY: check test lint fmt install

install:
	uv pip install -e ".[dev]"

check: lint test

lint:
	ruff check src tests
	ruff format --check src tests

fmt:
	ruff format src tests
	ruff check --fix src tests

test:
	pytest -q
