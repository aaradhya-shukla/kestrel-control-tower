# Non-Docker path. `docker compose up` is the documented one-command start.
-include .env
export

BACKEND := backend

.PHONY: dev test build lint frontend evals

dev:  ## build the store, then serve the API with reload on :8000
	cd $(BACKEND) && uv run kestrel serve --reload --port $(or $(APP_PORT),8000)

build:  ## copy the ops DB from PACK_PATH and build the DuckDB store
	cd $(BACKEND) && uv run kestrel build

lint:
	cd $(BACKEND) && uv run ruff check . && uv run ruff format --check .

test: lint  ## ruff + unit + golden (+ realdata when the DB is present)
	cd $(BACKEND) && uv run pytest

frontend:  ## install and build the front page (served by make dev from frontend/dist)
	cd frontend && npm ci && npm run build

evals:  ## ask-anything evals against the real model (needs ANTHROPIC_API_KEY and make build)
	cd $(BACKEND) && uv run python -m tests.evals.run
