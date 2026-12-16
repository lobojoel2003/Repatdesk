.PHONY: help install run demo test lint format check migrations docker-build up down

PYTHON ?= python
export REPATDESK_DEBUG ?= 1

help:  ## Show this help
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-12s %s\n", $$1, $$2}'

install:  ## Install development dependencies
	$(PYTHON) -m pip install -r requirements-dev.txt

run:  ## Run the development server
	$(PYTHON) manage.py migrate && $(PYTHON) manage.py runserver

demo:  ## Load fictional demo data
	$(PYTHON) manage.py seed_demo

test:  ## Run the test suite with coverage
	$(PYTHON) -m pytest --cov

lint:  ## Lint and check formatting
	ruff check . && ruff format --check .

format:  ## Format and auto-fix
	ruff format . && ruff check --fix .

migrations:  ## Fail if a model change has no migration
	$(PYTHON) manage.py makemigrations --check --dry-run

check: lint migrations test  ## Everything CI runs

docker-build:  ## Build the image with version metadata
	docker build --build-arg VERSION=$$($(PYTHON) -c "import repatdesk;print(repatdesk.__version__)") \
	  --build-arg GIT_SHA=$$(git rev-parse HEAD) -t repatdesk:local .

up:  ## Start with docker compose
	docker compose up -d

down:  ## Stop docker compose
	docker compose down
