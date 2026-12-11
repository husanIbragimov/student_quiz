COMPOSE = docker compose --env-file .envs/.env -f docker/compose.yml
LOCAL   = $(COMPOSE) -f docker/compose.local.yml
PROD    = $(COMPOSE) -f docker/compose.prod.yml

export HOST_UID := $(shell id -u)
export HOST_GID := $(shell id -g)

.PHONY: help init up down logs migrate migration superuser admin webhook test lint format shell prod-up prod-down

help: ## Show all commands
	@grep -E "^[a-z-]+:.*##" $(MAKEFILE_LIST) | sed -E "s/:.*## /\t/"

init: ## Create .envs/.env with a random JWT secret
	@test -f .envs/.env && echo ".envs/.env already exists" || \
		sed "s/^JWT_SECRET=.*/JWT_SECRET=$$(openssl rand -hex 32)/" .envs/.env.example > .envs/.env

up: init ## Start everything locally
	$(LOCAL) up -d --build

down: ## Stop everything
	$(LOCAL) down

logs: ## Follow logs
	$(LOCAL) logs -f api worker worker-email worker-ai beat

migration: ## Create a migration: make migration m="add product"
	$(LOCAL) run --rm api alembic revision --autogenerate -m "$(m)"

migrate: ## Apply migrations
	$(LOCAL) run --rm migrate

superuser: ## Create an admin
	$(LOCAL) run --rm api python -m src.create_superuser

admin: ## Make a Telegram user an admin: make admin tg=123456
	$(LOCAL) run --rm api python -m src.make_admin $(tg)

webhook: ## Connect the bot: make webhook url=https://example.com
	$(LOCAL) run --rm --no-deps api python -m src.set_webhook $(url)

test: ## Run tests (in a separate database)
	$(LOCAL) run --rm api pytest $(args)

lint: ## Check the code
	$(LOCAL) run --rm --no-deps api sh -c "ruff check . && ruff format --check ."

format: ## Format the code
	$(LOCAL) run --rm --no-deps api sh -c "ruff format . && ruff check --fix . && ruff format ."

shell: ## Open a shell in the api container
	$(LOCAL) exec api bash

prod-up: ## Start production
	$(PROD) up -d --build

prod-down: ## Stop production
	$(PROD) down
