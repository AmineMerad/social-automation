.PHONY: help dev check init seed evals gate judge build clean

help:
	@echo "Ledgerwise GTM platform"
	@echo "  make dev      - API (:8000) + dashboard (:5173) with one command"
	@echo "  make check    - branch + CLI sanity check"
	@echo "  make init     - initialise the database"
	@echo "  make seed     - initialise + demo data for the UI"
	@echo "  make evals    - run the eval harness (mock, no keys needed)"
	@echo "  make gate     - eval gate + judge (mock)"
	@echo "  make build    - production dashboard build"

# No need to activate the venv: every command calls .venv/bin/python directly.

dev:
	@echo "Branch: $$(git branch --show-current)"
	@echo "API      → http://localhost:8000/docs"
	@echo "Dashboard → http://localhost:5173"
	@echo "(Ctrl+C stops both)"
	@trap 'kill 0' INT TERM EXIT; \
		./.venv/bin/uvicorn api.app:app --port 8000 --reload & \
		(cd dashboard && npx vite --port 5173) & \
		wait

check:
	@echo "Branch: $$(git branch --show-current)"
	@./.venv/bin/python main.py --help | head -8

init:
	@./.venv/bin/python -m core.db

seed: init
	@./.venv/bin/python -m core.demo_seed

evals:
	@./.venv/bin/python evals/run_evals.py --agent --mock

gate:
	@./.venv/bin/python evals/run_evals.py --agent --mock --gate
	@./.venv/bin/python -m evals.judge --gate

build:
	@$(MAKE) -C dashboard build

clean:
	@pkill -f "uvicorn api.app" || true
	@pkill -f "vite --port 5173" || true
	@echo "dev servers stopped"
