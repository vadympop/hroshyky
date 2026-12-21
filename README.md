# hroshyky

Personal expense tracker with receipt scanning. A Telegram bot comes first, a web panel later.

Status: the bot has accounts, wallets in EUR and UAH, and default categories, in Ukrainian and
English. Entering expenses is the next step.

## Run it

You need Docker and a bot token from [@BotFather](https://t.me/BotFather).

```sh
cp .env.example .env    # fill in BOT_TOKEN, DB_PASSWORD and SIGNUP_CODE
docker compose up --build -d
curl http://127.0.0.1:8000/health
```

Compose applies the migrations first, then starts the services. The API listens on this machine only.

New users join with the link `https://t.me/<your bot>?start=<SIGNUP_CODE>`. With an empty
`SIGNUP_CODE`, anyone who finds the bot can create an account.

## Layout

| Path | What it is |
| --- | --- |
| `src/hroshyky/bot` | Telegram bot (aiogram, long polling) |
| `src/hroshyky/api` | HTTP API (FastAPI), only `/health` for now |
| `src/hroshyky/worker` | Background jobs: receipt lookups and exchange rates will go here |
| `src/hroshyky/domains` | Business rules and tables, one package each: users, wallets, categories |
| `src/hroshyky/core` | Settings, logging and database access |
| `migrations` | Alembic migrations |

## Develop

You need [uv](https://docs.astral.sh/uv/). The tests need a PostgreSQL 18 server and create their own
`hroshyky_test` database on it, so your development data is safe.

```sh
docker run -d --name hroshyky-dev-db -p 127.0.0.1:5432:5432 \
  -e POSTGRES_USER=hroshyky -e POSTGRES_PASSWORD=dev postgres:18
export DB_PASSWORD=dev

uv sync
uv run alembic upgrade head
uv run pytest
uv run ruff check && uv run ruff format --check && uv run mypy
```

Start one service without Docker with `uv run python -m hroshyky.bot` (or `api`, `worker`).

After changing models, create a migration with
`uv run alembic revision --autogenerate -m "add wallets"` and read it before committing.
