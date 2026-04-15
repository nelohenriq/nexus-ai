.PHONY: help install test lint format clean build docker docker-push release

help: ## Show this help message
	@echo "NEXUS Framework - Available commands:"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'

install: ## Install dependencies
	pip install -e ".[dev]"

install-all: ## Install all dependencies including docs
	pip install -e ".[dev,docs]"

test: ## Run unit tests
	python -m pytest tests/unit/ -v --tb=short

test-cov: ## Run tests with coverage
	python -m pytest tests/unit/ -v --tb=short --cov=src/nexus --cov-report=term --cov-report=html

test-all: ## Run all tests including integration
	python -m pytest tests/ -v --tb=short

lint: ## Run linting checks
	black --check src/ tests/
	isort --check-only src/ tests/
	flake8 src/ tests/ --max-line-length=100
	mypy src/ --ignore-missing-imports
	ruff check src/ tests/

format: ## Format code
	black src/ tests/
	isort src/ tests/

clean: ## Clean build artifacts
	rm -rf build/
	rm -rf dist/
	rm -rf *.egg-info
	rm -rf .pytest_cache
	rm -rf .mypy_cache
	rm -rf .ruff_cache
	rm -rf .coverage
	rm -rf htmlcov/
	find . -type d -name __pycache__ -exec rm -rf {} +

build: ## Build package
	python -m build

docker: ## Build Docker image
	docker build -t nexus:latest -f docker/Dockerfile .

docker-run: ## Run Docker container
	docker run -p 8000:8000 nexus:latest

docker-compose-up: ## Start Docker Compose services
	docker-compose -f docker/docker-compose.yml up -d

docker-compose-down: ## Stop Docker Compose services
	docker-compose -f docker/docker-compose.yml down

docker-push: ## Push Docker image to registry
	docker tag nexus:latest $(REGISTRY)/nexus:latest
	docker push $(REGISTRY)/nexus:latest

release: ## Create a new release
	@if [ -z "$(VERSION)" ]; then \
		echo "Usage: make release VERSION=x.y.z"; \
		exit 1; \
	fi
	git tag -a v$(VERSION) -m "Release v$(VERSION)"
	git push origin v$(VERSION)

pre-commit: ## Run pre-commit hooks
	pre-commit run --all-files

dev-server: ## Start development server
	uvicorn nexus.api.rest:app --reload --host 0.0.0.0 --port 8000

docs: ## Build documentation
	cd docs && make html

docs-serve: ## Serve documentation locally
	cd docs && make serve

.DEFAULT_GOAL := help
