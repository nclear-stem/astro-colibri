.PHONY: install dev install-dev test lint typecheck clean

install:
	pip install -e .

dev: install-dev

install-dev:
	pip install -e ".[dev]"

test:
	python -m pytest tests/ -v

lint:
	ruff check src/acolibri/ tests/

typecheck:
	python -m mypy src/acolibri/ --ignore-missing-imports || true

clean:
	rm -rf build/ dist/ *.egg-info/
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name '*.pyc' -delete
