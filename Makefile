# Multi-Agent RAG System - Makefile

.PHONY: help install dev test lint format build up down logs clean

# Default target
help:
	@echo "Multi-Agent RAG System - Development Commands"
	@echo ""
	@echo "Usage: make <target>"
	@echo ""
	@echo "Targets:"
	@echo "  install     Install all dependencies"
	@echo "  dev         Start development environment"
	@echo "  test        Run all tests"
	@echo "  lint        Run linting"
	@echo "  format      Format code"
	@echo "  build       Build Docker images"
	@echo "  up          Start all services"
	@echo "  down        Stop all services"
	@echo "  logs        View logs"
	@echo "  clean       Clean up containers and volumes"
	@echo "  migrate     Run database migrations"
	@echo "  shell       Open backend shell"

# Install dependencies
install:
	cd backend && pip install -e ".[dev]"
	cd frontend && npm ci

# Start development environment
dev:
	docker-compose -f docker-compose.yml -f docker-compose.dev.yml up -d
	@echo "Services started:"
	@echo "  Frontend: http://localhost:3000"
	@echo "  Backend API: http://localhost:8000"
	@echo "  API Docs: http://localhost:8000/docs"
	@echo "  Grafana: http://localhost:3001"
	@echo "  Prometheus: http://localhost:9090"

# Run tests
test:
	cd backend && pytest -v --cov=app --cov-report=term-missing
	cd frontend && npm run test -- --run

# Run linting
lint:
	cd backend && ruff check . && mypy app
	cd frontend && npm run lint

# Format code
format:
	cd backend && ruff format . && ruff check --fix .
	cd frontend && npx prettier --write .

# Build Docker images
build:
	docker-compose build --parallel

# Start services
up:
	docker-compose up -d

# Stop services
down:
	docker-compose down

# View logs
logs:
	docker-compose logs -f

# Follow specific service logs
logs-backend:
	docker-compose logs -f backend

logs-frontend:
	docker-compose logs -f frontend

logs-celery:
	docker-compose logs -f celery-worker

# Clean up
clean:
	docker-compose down -v --remove-orphans
	docker system prune -f

# Database migrations
migrate:
	cd backend && alembic upgrade head

migrate-create:
	@read -p "Migration message: " msg; \
	cd backend && alembic revision --autogenerate -m "$$msg"

# Open backend shell
shell:
	docker-compose exec backend bash

# Database shell
db-shell:
	docker-compose exec postgres psql -U rag_user -d multi_agent_rag

# Redis shell
redis-shell:
	docker-compose exec redis redis-cli

# ChromaDB shell
chroma-shell:
	docker-compose exec chromadb bash

# Ollama management
ollama-pull:
	@read -p "Model name (e.g., llama3.1:8b): " model; \
	docker-compose exec ollama ollama pull $$model

ollama-list:
	docker-compose exec ollama ollama list

# Frontend dev server
frontend-dev:
	cd frontend && npm run dev

# Backend dev server
backend-dev:
	cd backend && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Run specific test
test-backend:
	cd backend && pytest -v --cov=app --cov-report=term-missing

test-frontend:
	cd frontend && npm run test -- --run

# Type checking
typecheck:
	cd backend && mypy app
	cd frontend && npx tsc --noEmit

# Security scan
security:
	cd backend && pip-audit
	cd frontend && npm audit

# Generate OpenAPI spec
openapi:
	cd backend && python -c "from app.main import app; import json; print(json.dumps(app.openapi(), indent=2))" > openapi.json

# Performance test
perf-test:
	@echo "Running performance tests..."
	cd backend && locust -f tests/locustfile.py --headless -u 100 -r 10 -t 60s --host=http://localhost:8000

# Database backup
db-backup:
	docker-compose exec postgres pg_dump -U rag_user multi_agent_rag > backup_$(date +%Y%m%d_%H%M%S).sql

# Database restore
db-restore:
	@read -p "Backup file: " file; \
	docker-compose exec -T postgres psql -U rag_user multi_agent_rag < $$file