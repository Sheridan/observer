start:
	PYTHONPATH=src python -m observer config.yaml

test:
	pytest tests
