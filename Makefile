# Single location for the project environment, disposable by design:
# `make clean` removes it along with the rest of trash/.
export UV_PROJECT_ENVIRONMENT := trash/.venv

.PHONY: start venv test clean

start:
	PYTHONPATH=src uv run python -m observer config.yaml

venv:
	uv sync

test: venv
	uv run pytest tests

clean:
	rm -rf trash
	find . -type d \( -name __pycache__ -o -name .pytest_cache \) -prune -exec rm -rf {} +
