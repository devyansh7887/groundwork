# Run from the project root. A system Node installation works in a fresh checkout.
export PATH := $(CURDIR)/.local/bin:$(CURDIR)/.venv/bin:$(PATH)
export NEXT_TELEMETRY_DISABLED := 1
PYTHON ?= python

.PHONY: demo api evaluate evaluate-model check
demo:
	cd frontend && npm run demo

api:
	cd backend && $(PYTHON) -m uvicorn main:app --host 127.0.0.1 --port 8000 --no-access-log --limit-concurrency 20

evaluate:
	PYTHON="$(PYTHON)" sh scripts/evaluate.sh

evaluate-model:
	PYTHON="$(PYTHON)" sh scripts/evaluate.sh --generate

check:
	cd backend && $(PYTHON) -m pip check && $(PYTHON) -m ruff check . && $(PYTHON) -B -m pytest tests -q --tb=short
	cd frontend && npm run lint && npm run typecheck && npm run build && npm run test:e2e && npm run build:portfolio && npm run test:portfolio
