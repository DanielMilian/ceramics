# Argila Studio (FICTIONAL data). Run from the repo root.
PY  ?= .venv/bin/python
DBT ?= $(CURDIR)/.venv/bin/dbt

.NOTPARALLEL:
.PHONY: all generate load build check ml export

all: generate load build check ml export

generate:
	$(PY) scripts/generate_data.py

load:
	$(PY) scripts/load_duckdb.py

build:
	cd dbt && $(DBT) build

check:
	$(PY) spec/check_spec.py
	$(PY) spec/check_insights.py
	$(PY) spec/check_marts.py

ml:
	$(PY) scripts/build_email_list.py

export:
	$(PY) scripts/export_marts.py
