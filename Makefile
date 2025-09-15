PY := python

.PHONY: test
test:
	PYTHONPATH=src $(PY) -m pytest -q tests/unit/test_cli.py

.PHONY: test-all
test-all:
	PYTHONPATH=src $(PY) -m pytest -q

.PHONY: setup
setup:
	$(PY) -m pip install -U pip
	$(PY) -m pip install -e .[dev]

.PHONY: smoke-validate
smoke-validate:
	bash scripts/smoke_validate.sh
