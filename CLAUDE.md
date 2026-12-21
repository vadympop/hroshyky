# hroshyky

Personal expense tracker with receipt scanning. Part 1 is a Telegram bot, Part 2 adds a web panel.

- [Requirements](https://claude.ai/artifact/9QTsHhgiYq78RY6U442cVq)
- [Part 1 plan](https://claude.ai/artifact/YVTChUZzdbsBdRwBi1RwUM): six steps, one pull request each

## Commands

The tests need a PostgreSQL 18 server and `DB_PASSWORD` in the environment; see "Develop" in
[README.md](README.md). They recreate their own `hroshyky_test` database.

```sh
uv sync
uv run pytest                      # one file: uv run pytest tests/test_bot.py
uv run ruff check --fix && uv run ruff format
uv run mypy
uv run alembic revision --autogenerate -m "add wallets"
uv run alembic upgrade head
```

Lint, format, types and tests must pass before every push. CI runs the same checks.

## Architecture

- `bot`, `api` and `worker` in `src/hroshyky` are three processes from one package. Keep them thin:
  business rules go in shared modules that all three can import.
- The bot calls the shared code directly, not through the HTTP API.
- `config.py` holds all settings. Only the bot needs `BOT_TOKEN`, so it has its own `BotSettings`.
- Models inherit from `Base` in `db.py`. When you add a module with models, import it in
  `migrations/env.py`, or autogenerate will not see it.

## Rules

- Money is `Decimal` in Python and `numeric` in PostgreSQL, never float.
- Every table with user data has `user_id`, and every query on it filters by `user_id`.
- A user is an internal account. The Telegram ID is only one of its linked logins, never the key.
- Every bot text exists in Ukrainian and English, in `bot/texts.py`.
- The bot answers in private chats only.
- Never edit a migration that is already on `main`; add a new one.
- Secrets come from environment variables. Never commit them, and never commit real receipts.
- Code, comments and docs are in English.

## Git

- Branches: `feature/`, `fix/`, `chore/` or `refactor/`, then a short name: `feature/wallets`.
  No part or step numbers.
- Commits follow [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/):
  `feat(bot): add wallet creation`. Types: `feat`, `fix`, `refactor`, `test`, `docs`, `build`, `ci`,
  `chore`. Scopes: `bot`, `api`, `worker`, `db`.
- Commit in small steps: one logical change per commit, with its tests. Never one commit for a whole
  pull request.
- Pull request titles are plain sentences without a type prefix or part number: `Add wallets`.
- No links to Claude chats or sessions in pull requests or commit messages.
