SHELL := /bin/bash
export PYTHONPATH := backend
.PHONY: setup dev test backend-test web-test e2e models local-model check
setup:
	bash scripts/setup.sh
models:
	.venv/bin/python scripts/models.py bge
local-model:
	bash scripts/setup.sh --local-model
dev:
	.venv/bin/python scripts/dev.py
backend-test:
	.venv/bin/python -m pytest backend -q
web-test:
	npm --prefix frontend run build
e2e:
	npm --prefix frontend test
test: backend-test web-test e2e
check:
	.venv/bin/ruff check backend scripts
	npm --prefix frontend run typecheck
