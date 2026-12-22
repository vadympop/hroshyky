# Short names for the everyday commands. `make` alone lists them.
# The recipes use no Unix tools, so they also work with make on Windows.

.DEFAULT_GOAL := help
.PHONY: help install services stop-services migrate migration bot api worker \
	test lint types format check up down logs owner-link update

# Password of the development database that `make services` creates.
DB_PASSWORD ?= dev

help:
	$(info Develop)
	$(info   make install            install the dependencies)
	$(info   make services           start PostgreSQL and Redis for development)
	$(info   make stop-services      stop them, the data stays)
	$(info   make migrate            apply the migrations)
	$(info   make migration m="..."  create a migration from the changed models)
	$(info   make bot                run the bot, by polling)
	$(info   make api                run the API)
	$(info   make worker             run the worker)
	$(info )
	$(info Check)
	$(info   make check              lint, types and tests, the same as CI)
	$(info   make test               run the tests; one file: make test t=tests/bot/test_wallets.py)
	$(info   make lint               check the style without changing files)
	$(info   make types              check the types)
	$(info   make format             fix the style)
	$(info )
	$(info Run everything in Docker)
	$(info   make up                 build and start all services)
	$(info   make down               stop them, the data stays)
	$(info   make logs               follow the logs)
	$(info   make owner-link         print the link that makes you an owner)
	$(info   make update             on a server: make a backup and start the newest version)
	@cd .

install:
	uv sync

# Starts the containers, or creates them the first time.
services:
	docker start hroshyky-dev-db || docker run -d --name hroshyky-dev-db -p 127.0.0.1:5432:5432 -e POSTGRES_USER=hroshyky -e POSTGRES_PASSWORD=$(DB_PASSWORD) postgres:18
	docker start hroshyky-dev-redis || docker run -d --name hroshyky-dev-redis -p 127.0.0.1:6379:6379 redis:8

stop-services:
	docker stop hroshyky-dev-db hroshyky-dev-redis

migrate:
	uv run alembic upgrade head

migration:
	$(if $(m),,$(error Say what changes: make migration m="add wallets"))
	uv run alembic revision --autogenerate -m "$(m)"

# Without Docker there is usually no public address for a webhook.
bot: export BOT_MODE = polling
bot:
	uv run python -m hroshyky.bot

api:
	uv run python -m hroshyky.api

worker:
	uv run python -m hroshyky.worker

test:
	uv run pytest $(t)

lint:
	uv run ruff check
	uv run ruff format --check

types:
	uv run mypy

format:
	uv run ruff check --fix
	uv run ruff format

check: lint types test

up:
	docker compose up --build -d

down:
	docker compose down

logs:
	docker compose logs -f

owner-link:
	docker compose exec bot python -m hroshyky.bot.owner_link

# Stops if there is no backup, because the new version can change the database.
update:
	git pull --ff-only
	docker compose exec backup backup now
	docker compose up --build -d
