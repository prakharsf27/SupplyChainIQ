.PHONY: help setup-backend setup-frontend dev-backend dev-frontend test test-backend test-frontend lint build docker-up docker-down

PYTHON ?= python3.11
VENV := backend/.venv

help:
	@echo "SupplyChainIQ development commands:"
	@echo "  make setup-backend   Create Python 3.11 venv and install backend dependencies"
	@echo "  make setup-frontend  Install frontend npm dependencies"
	@echo "  make dev-backend     Run FastAPI backend with reload on :8000"
	@echo "  make dev-frontend    Run Vite React frontend on :5173"
	@echo "  make test            Run backend and frontend tests"
	@echo "  make lint            Run backend ruff and frontend eslint"
	@echo "  make build           Build frontend production bundle"
	@echo "  make docker-up       Start Postgres, backend, and frontend via Docker Compose"
	@echo "  make docker-down     Stop Docker Compose services"

setup-backend:
	@if command -v uv >/dev/null 2>&1; then \
		uv venv --python 3.11 $(VENV) && uv pip install --python $(VENV)/bin/python -r backend/requirements.txt; \
	else \
		$(PYTHON) -m venv $(VENV) && $(VENV)/bin/pip install --upgrade pip && $(VENV)/bin/pip install -r backend/requirements.txt; \
	fi

setup-frontend:
	cd frontend && npm install

dev-backend:
	cd backend && .venv/bin/uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

dev-frontend:
	cd frontend && npm run dev

test: test-backend test-frontend

test-backend:
	cd backend && .venv/bin/pytest -v

test-frontend:
	cd frontend && npm test -- --run

lint:
	cd backend && .venv/bin/ruff check app tests
	cd frontend && npm run lint

build:
	cd frontend && npm run build

docker-up:
	docker compose up --build -d

docker-down:
	docker compose down
