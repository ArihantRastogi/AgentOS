.PHONY: install test test-unit test-integration test-e2e up down bootstrap validate validate-all lint

install:
	pip install -e ".[dev]"

test:
	pytest tests/unit tests/integration -v --cov=agentos --cov-report=term-missing --cov-fail-under=80

test-unit:
	pytest tests/unit/ -v

test-integration:
	pytest tests/integration/ -v

test-e2e:
	pytest tests/e2e/ -v -m e2e

test-all:
	pytest tests/ -v --cov=agentos --cov-report=term-missing

up:
	@if docker info >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then \
		docker compose -f deploy/docker-compose.yml up --build -d; \
	else \
		bash deploy/up.sh; \
	fi

down:
	@if docker info >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then \
		docker compose -f deploy/docker-compose.yml down; \
	else \
		bash deploy/down.sh; \
	fi

bootstrap:
	python deploy/bootstrap.py http://localhost:8090

validate:
	python -c "from agentos.apps.parser import parse_app_file; from agentos.apps.validator import validate_app; \
	 validate_app(parse_app_file('templates/examples/text-pipeline/app.yaml')); \
	 validate_app(parse_app_file('templates/examples/data-workbench/app.yaml')); \
	 print('App manifests OK')"

validate-all: lint validate test
	@echo "All validations passed."

lint:
	python -m compileall agentos tests deploy
