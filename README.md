# hroshyky

Personal expense tracker with receipt scanning. A Telegram bot comes first, a web panel later.

Status: the bot has accounts, invitations, wallets in EUR and UAH, and default categories, in
Ukrainian and English. Entering expenses is the next step.

## Run it

You need Docker and a bot token from [@BotFather](https://t.me/BotFather).

```sh
cp .env.example .env    # fill it in
docker compose up --build -d
curl http://127.0.0.1:8000/health
```

Compose applies the migrations first, then starts the services. The API listens on this machine only.

### Webhook or polling

The bot receives messages by webhook. Telegram needs a public HTTPS address for that, so put a
reverse proxy in front of the bot, which listens on `127.0.0.1:8080`. With
[Caddy](https://caddyserver.com/docs/automatic-https), which gets the certificate by itself:

```
bot.example.com {
    reverse_proxy 127.0.0.1:8080
}
```

Then set `WEBHOOK_URL=https://bot.example.com/telegram`. The bot registers this address with Telegram
each time it starts, and accepts only requests that carry the secret it registered.

Without a public address, for example on your own computer, set `BOT_MODE=polling`. Use a separate
bot token there: switching a bot to polling removes its webhook.

### New users

Nobody can join without an invitation. Create the first one, for yourself, on the server:

```sh
docker compose exec bot python -m hroshyky.bot.owner_link
```

It prints a link that makes whoever opens it an owner, so do not share it. It also works for an
account that already exists. Every link works once and expires after 7 days.

The owner invites other people with the ✉️ Invitations button in the bot, sees there who joined, and
can cancel a link nobody has used yet.

## Layout

| Path | What it is |
| --- | --- |
| `src/hroshyky/bot` | Telegram bot (aiogram, webhook or long polling) |
| `src/hroshyky/api` | HTTP API (FastAPI), only `/health` for now |
| `src/hroshyky/worker` | Background jobs: receipt lookups and exchange rates will go here |
| `src/hroshyky/domains` | Business rules and tables, one package each: users, invitations, wallets, categories |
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

Start one service without Docker with `uv run python -m hroshyky.api` (or `worker`, `bot`). The bot
also needs `BOT_TOKEN` and `BOT_MODE=polling`.

After changing models, create a migration with
`uv run alembic revision --autogenerate -m "add wallets"` and read it before committing.
