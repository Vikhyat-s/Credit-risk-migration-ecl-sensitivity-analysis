PYTHON ?= python3
MPLCONFIGDIR ?= /tmp/credit-migration-mpl

.PHONY: install lint test check ingest analyze stress report

install:
	$(PYTHON) -m pip install -e ".[dev]"

lint:
	PYTHONPATH=src ruff check .

test:
	MPLCONFIGDIR=$(MPLCONFIGDIR) PYTHONPATH=src pytest

check: lint test

ingest:
	MPLCONFIGDIR=$(MPLCONFIGDIR) PYTHONPATH=src $(PYTHON) -m credit_migration_lab.cli ingest

analyze:
	MPLCONFIGDIR=$(MPLCONFIGDIR) PYTHONPATH=src $(PYTHON) -m credit_migration_lab.cli analyze --bootstrap-iterations 20

stress:
	MPLCONFIGDIR=$(MPLCONFIGDIR) PYTHONPATH=src $(PYTHON) -m credit_migration_lab.cli stress

report:
	MPLCONFIGDIR=$(MPLCONFIGDIR) PYTHONPATH=src $(PYTHON) -m credit_migration_lab.cli report --bootstrap-iterations 20
